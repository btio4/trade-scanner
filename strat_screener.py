#!/usr/bin/env python3
"""
Escàner "R" amb filtre de marcs temporals alts (estil The Strat)
================================================================

PATRÓ R (3 velles)
  Vela 1: crea un rang [L1, H1].
  Vela 2: trenca UN dels extrems de la vela 1 i TANCA DINS del rang de la vela 1
          (trencament fallit).
  Vela 3: el preu va a buscar l'extrem contrari del rang de la vela 1.

  - Trenca el mínim i tanca dins  -> R ALCISTA  (objectiu = H1)
  - Trenca el màxim i tanca dins  -> R BAIXISTA (objectiu = L1)

FILTRE DE DIRECCIÓ (marcs alts)
  Es busca la R a: Any (Y), 6 mesos (6M), Trimestre (Q), Mes (M), Setmana (W) i Dia (D).
  El senyal d'operació surt del Dia o de la Setmana. Cada marc superior
  pot estar a favor, en contra o neutre:

  - Si un marc GRAN (Y, 6M, Q) va EN CONTRA -> es descarta (o es redueix molt el risc
    amb --conflict reduce).
  - Si un marc MITJÀ (M, W) va en contra     -> el risc es redueix a la meitat.
  - Cal que almenys --min-big marcs grans (per defecte 1) tinguin una R a favor.

PLA DE TRADE
  Entrada = últim tancament · Estop = extrem de la vela 2 (+0,1 ATR de marge)
  Objectiu = extrem contrari de la vela 1 · Només es mostren trades amb R:R >= 1,5

ÚS
    py strat_screener.py --capital 10000 --risk 1 --top 10
    py strat_screener.py --shorts            # inclou també senyals baixistes
    py strat_screener.py --min-big 0         # no exigeix cap R a favor als marcs grans
    py strat_screener.py --conflict reduce   # en comptes de descartar, entra més conservador

Només fa servir velles CONFIRMADES: la vela d'avui s'ignora sempre (--include-today per conservar-la).
Un dia entre setmana, la vela 2 és la d'ahir (dia) o la de la setmana passada (setmana);
en cap de setmana, l'última vela és la de divendres.
AVÍS: eina d'ajuda a la decisió, no un consell financer. Valida les regles amb backtest.
"""

import argparse
import math
import os
import sys
from datetime import date, datetime
from io import StringIO

import numpy as np
import pandas as pd

DEFAULTS = dict(
    capital=10_000.0,
    risk_pct=1.0,
    max_pos_pct=25.0,
    min_rr=1.5,
    stop_buffer_atr=0.1,
    min_dollar_vol=20e6,
    min_price=5.0,
    top=10,
    min_big=1,
    conflict="discard",   # 'discard' o 'reduce'
    shorts=False,
)

LADDER = ["Y", "6M", "Q", "M", "W", "D"]   # de gran a petit
BIG = ["Y", "6M", "Q"]
MED = ["M", "W"]
SIGNAL_TFS = ["D", "W"]

FALLBACK_UNIVERSE = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "JPM", "V",
    "UNH", "XOM", "LLY", "COST", "HD", "PG", "NFLX", "AMD", "CRM", "ADBE",
]


# ----------------------------------------------------------------------------
# UNIVERS I DADES
# ----------------------------------------------------------------------------
def load_universe(source: str) -> list:
    if source.lower() == "sp500":
        try:
            import requests
            r = requests.get(
                "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
                headers={"User-Agent": "Mozilla/5.0"}, timeout=20,
            )
            r.raise_for_status()
            table = pd.read_html(StringIO(r.text))[0]
            return [t.replace(".", "-") for t in table["Symbol"].tolist()]
        except Exception as e:
            print(f"[!] No s'ha pogut baixar la llista S&P 500 ({e}). Faig servir una llista reduïda.")
            return FALLBACK_UNIVERSE
    with open(source, encoding="utf-8") as f:
        raw = f.read().replace(",", "\n").split()
    return sorted({t.strip().upper() for t in raw if t.strip() and not t.startswith("#")})


def download_prices(tickers: list, period: str = "5y") -> dict:
    import yfinance as yf

    data = yf.download(tickers, period=period, auto_adjust=True, group_by="ticker",
                       threads=True, progress=False)
    out = {}
    for t in tickers:
        try:
            df = data[t] if len(tickers) > 1 else data
            df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
            if len(df) >= 100:
                out[t] = df
        except Exception:
            continue
    return out


def drop_current_day(prices: dict, include_today: bool = False) -> dict:
    """Només velles CONFIRMADES: s'ignora la vela amb la data d'avui.

    Així, un dia entre setmana, la 'vela 2' és sempre la del dia anterior (ja tancada)
    i la setmana en curs es tracta com a vela en formació. En cap de setmana l'última
    vela és la de divendres, que ja és tancada, i es fa servir. Amb include_today=True
    (--include-today) es conserva la vela d'avui, només recomanable després del tancament.
    """
    if include_today:
        return prices
    today = date.today()
    out, dropped = {}, 0
    for t, df in prices.items():
        if df.index[-1].date() == today:
            df = df.iloc[:-1]
            dropped += 1
        out[t] = df
    if dropped:
        print(f"[i] Vela d'avui ({today:%d/%m}) ignorada: només es fan servir velles confirmades.")
    return out


# ----------------------------------------------------------------------------
# MARCS TEMPORALS
# ----------------------------------------------------------------------------
def tf_key(idx: pd.DatetimeIndex, tf: str) -> np.ndarray:
    """Clau entera que identifica el període (setmana, mes...) de cada data."""
    year = np.asarray(idx.year, dtype="int64")
    month = np.asarray(idx.month, dtype="int64")
    if tf == "W":
        iso = idx.isocalendar()
        return (iso["year"].to_numpy(dtype="int64") * 100
                + iso["week"].to_numpy(dtype="int64"))
    if tf == "M":
        return year * 100 + month
    if tf == "Q":
        return year * 10 + (month - 1) // 3 + 1
    if tf == "6M":
        return year * 10 + (month > 6).astype("int64") + 1
    if tf == "Y":
        return year
    raise ValueError(tf)


def to_timeframe(df: pd.DataFrame, tf: str) -> pd.DataFrame:
    tmp = df.copy()
    tmp["date"] = df.index
    if tf == "D":
        return tmp
    return tmp.groupby(tf_key(df.index, tf)).agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last",
         "Volume": "sum", "date": "last"}
    )


def split_closed(df_tf: pd.DataFrame, tf: str, last_date: pd.Timestamp):
    """Separa les velles tancades de la vela en formació (la 'vela 3' actual)."""
    if tf == "D":
        return df_tf, None
    nxt = last_date + pd.offsets.BDay(1)
    k_last = tf_key(pd.DatetimeIndex([last_date]), tf)[0]
    k_next = tf_key(pd.DatetimeIndex([nxt]), tf)[0]
    if k_next != k_last:          # el període ja ha acabat
        return df_tf, None
    return df_tf.iloc[:-1], df_tf.iloc[-1]


# ----------------------------------------------------------------------------
# PATRÓ R
# ----------------------------------------------------------------------------
def detect_r(c1, c2) -> int:
    """+1 = R alcista, -1 = R baixista, 0 = res."""
    h1, l1 = c1["High"], c1["Low"]
    h2, l2, cl2 = c2["High"], c2["Low"], c2["Close"]
    if not (l1 <= cl2 <= h1):                 # ha de tancar DINS del rang de la vela 1
        return 0
    if l2 < l1 and h2 <= h1:                  # trenca només el mínim
        return 1
    if h2 > h1 and l2 >= l1:                  # trenca només el màxim
        return -1
    return 0


def r_state(df: pd.DataFrame, tf: str, last_date: pd.Timestamp) -> dict:
    tfdf = to_timeframe(df, tf)
    closed, forming = split_closed(tfdf, tf, last_date)
    if len(closed) < 2:
        return dict(bias=0, active=False)
    c1, c2 = closed.iloc[-2], closed.iloc[-1]
    bias = detect_r(c1, c2)
    if bias == 0:
        return dict(bias=0, active=False)
    active = True
    if forming is not None:
        # La R deixa d'estar activa si la vela en formació ja ha arribat a l'objectiu
        # o ja ha trencat l'extrem de la vela 2 (estop).
        if bias == 1:
            active = forming["High"] < c1["High"] and forming["Low"] >= c2["Low"]
        else:
            active = forming["Low"] > c1["Low"] and forming["High"] <= c2["High"]
    return dict(bias=bias, active=bool(active), c1=c1, c2=c2)


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    prev = df["Close"].shift(1)
    tr = pd.concat([df["High"] - df["Low"], (df["High"] - prev).abs(),
                    (df["Low"] - prev).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def symbol(state: dict) -> str:
    if state["bias"] == 0:
        return "·"
    if not state["active"]:
        return "~"                      # R ja resolta o invalidada
    return "↑" if state["bias"] == 1 else "↓"


# ----------------------------------------------------------------------------
# ANÀLISI D'UN TIQUET
# ----------------------------------------------------------------------------
def analyze_ticker(ticker: str, df: pd.DataFrame, cfg: dict) -> list:
    last_date = df.index[-1]
    close = float(df["Close"].iloc[-1])
    vol20 = float(df["Volume"].tail(20).mean())
    if close < cfg["min_price"] or close * vol20 < cfg["min_dollar_vol"]:
        return []
    atr14 = float(atr(df).iloc[-1])
    if not np.isfinite(atr14) or atr14 <= 0:
        return []

    states = {tf: r_state(df, tf, last_date) for tf in LADDER}
    results = []

    for tf in SIGNAL_TFS:
        st = states[tf]
        if st["bias"] == 0 or not st["active"]:
            continue
        d = st["bias"]
        if d == -1 and not cfg["shorts"]:
            continue

        # --- Filtre de direcció amb els marcs superiors ---
        htfs = LADDER[:LADDER.index(tf)]

        def eff(t):
            s = states[t]
            return s["bias"] if s["active"] else 0

        big_al = sum(eff(t) == d for t in htfs if t in BIG)
        big_op = sum(eff(t) == -d for t in htfs if t in BIG)
        med_al = sum(eff(t) == d for t in htfs if t in MED)
        med_op = sum(eff(t) == -d for t in htfs if t in MED)

        mult = 1.0
        if big_op > 0:
            if cfg["conflict"] == "discard":
                continue
            mult = 0.25
        if med_op > 0:
            mult = min(mult, 0.5)
        if big_al < cfg["min_big"]:
            continue

        # --- Pla de trade ---
        c1, c2 = st["c1"], st["c2"]
        buf = cfg["stop_buffer_atr"] * atr14
        entry = close
        if d == 1:
            stop, target = float(c2["Low"]) - buf, float(c1["High"])
            risk, reward = entry - stop, target - entry
        else:
            stop, target = float(c2["High"]) + buf, float(c1["Low"])
            risk, reward = stop - entry, entry - target
        if risk <= 0 or reward <= 0:
            continue
        rr = reward / risk
        if rr < cfg["min_rr"]:
            continue

        risk_amt = cfg["capital"] * cfg["risk_pct"] / 100 * mult
        shares = math.floor(risk_amt / risk)
        shares = min(shares, math.floor(cfg["capital"] * cfg["max_pos_pct"] / 100 / entry))
        if shares < 1:
            continue

        # Referència d'entrada en retrocés (50% de la vela 2), si millora l'entrada
        mid = (float(c2["High"]) + float(c2["Low"])) / 2
        retro = mid if ((d == 1 and stop < mid < entry) or (d == -1 and entry < mid < stop)) else np.nan

        score = 25 + 15 * big_al + 5 * med_al + min(15, 5 * (rr - 1))
        score = int(min(100, round(score)))

        results.append(dict(
            ticker=ticker, marc=tf, dir="LONG" if d == 1 else "SHORT", score=score,
            entrada=round(entry, 2), estop=round(stop, 2), objectiu=round(target, 2),
            rr=round(rr, 1), risc_pct=round(risk / entry * 100, 1),
            accions=shares, posicio=round(shares * entry, 0),
            perdua_max=round(shares * risk, 0), risc_x=mult,
            retroces_50=round(retro, 2) if np.isfinite(retro) else np.nan,
            rang_v1=f"{float(c1['Low']):.2f}-{float(c1['High']):.2f}",
            alineacio=" ".join(f"{t}{symbol(states[t])}" for t in htfs),
        ))
    return results


# ----------------------------------------------------------------------------
# AVÍS DE RESULTATS, SORTIDA, TELEGRAM
# ----------------------------------------------------------------------------
def earnings_flag(ticker: str, days: int = 14) -> str:
    try:
        import yfinance as yf
        cal = yf.Ticker(ticker).calendar
        dates = cal.get("Earnings Date") if isinstance(cal, dict) else None
        if dates:
            nxt = min(pd.to_datetime(x).date() for x in dates)
            delta = (nxt - date.today()).days
            if 0 <= delta <= days:
                return f"RESULTATS en {delta}d"
    except Exception:
        pass
    return ""


def format_summary(df: pd.DataFrame, cfg: dict) -> str:
    lines = [f"📊 Escàner R — {date.today():%d/%m/%Y}",
             f"Capital {cfg['capital']:,.0f} · risc {cfg['risk_pct']}%/trade", ""]
    for _, r in df.iterrows():
        warn = f"  ⚠️ {r['avis']}" if r.get("avis") else ""
        red = "" if r["risc_x"] == 1 else f" · risc reduït x{r['risc_x']}"
        retro = f" · retrocés 50%: {r['retroces_50']}" if pd.notna(r["retroces_50"]) else ""
        lines.append(
            f"{r['ticker']} {r['dir']} [{r['marc']}] puntuació {r['score']} · R:R {r['rr']}\n"
            f"  entrada {r['entrada']} · estop {r['estop']} · objectiu {r['objectiu']}{retro}\n"
            f"  {int(r['accions'])} accions (~{r['posicio']:,.0f}) · pèrdua màx {r['perdua_max']:,.0f}{red}\n"
            f"  vela 1: {r['rang_v1']} · marcs alts: {r['alineacio']}{warn}"
        )
    lines += ["", "Llegenda marcs: ↑ R alcista · ↓ R baixista · · cap R · ~ R ja resolta"]
    return "\n".join(lines)


def send_telegram(text: str):
    import requests
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat:
        print("[!] Defineix TELEGRAM_TOKEN i TELEGRAM_CHAT_ID per enviar avisos.")
        return
    requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                  data={"chat_id": chat, "text": text[:4000]}, timeout=20)


# ----------------------------------------------------------------------------
# PRINCIPAL
# ----------------------------------------------------------------------------
def run(prices: dict, cfg: dict) -> pd.DataFrame:
    rows = []
    for t, df in prices.items():
        rows.extend(analyze_ticker(t, df, cfg))
    if not rows:
        return pd.DataFrame()
    return (pd.DataFrame(rows).sort_values(["score", "rr"], ascending=False)
            .head(cfg["top"]).reset_index(drop=True))


def main():
    p = argparse.ArgumentParser(description="Escàner R amb filtre de marcs temporals alts")
    p.add_argument("--universe", default="sp500", help="'sp500' o ruta a un fitxer de tiquets")
    p.add_argument("--capital", type=float, default=DEFAULTS["capital"])
    p.add_argument("--risk", type=float, default=DEFAULTS["risk_pct"], help="%% de risc per trade")
    p.add_argument("--top", type=int, default=DEFAULTS["top"])
    p.add_argument("--min-rr", type=float, default=DEFAULTS["min_rr"])
    p.add_argument("--min-big", type=int, default=DEFAULTS["min_big"],
                   help="mínim de marcs grans (Y/6M/Q) amb R a favor (0-3)")
    p.add_argument("--conflict", choices=["discard", "reduce"], default=DEFAULTS["conflict"],
                   help="què fer si un marc gran va en contra")
    p.add_argument("--shorts", action="store_true", help="inclou senyals baixistes (SHORT)")
    p.add_argument("--include-today", action="store_true",
                   help="conserva la vela d'avui (per defecte s'ignora: només velles confirmades)")
    p.add_argument("--no-earnings", action="store_true")
    p.add_argument("--telegram", action="store_true")
    p.add_argument("--out", default="resultats")
    a = p.parse_args()

    cfg = {**DEFAULTS, "capital": a.capital, "risk_pct": a.risk, "top": a.top,
           "min_rr": a.min_rr, "min_big": a.min_big, "conflict": a.conflict,
           "shorts": a.shorts}

    tickers = load_universe(a.universe)
    print(f"Descarregant {len(tickers)} tiquets (5 anys)...")
    prices = drop_current_day(download_prices(tickers), a.include_today)
    if not prices:
        sys.exit("No s'han pogut baixar dades. Revisa la connexió.")

    result = run(prices, cfg)
    if result.empty:
        print("Cap candidata avui amb aquests filtres. És normal: no cal operar cada dia.\n"
              "Pots provar --min-big 0 per veure patrons sense exigir alineació als marcs grans.")
        return

    result["avis"] = "" if a.no_earnings else [earnings_flag(t) for t in result["ticker"]]

    summary = format_summary(result, cfg)
    print("\n" + summary)          # primer es mostra el resultat, passi el que passi amb el CSV

    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, f"escaner_R_{date.today():%Y%m%d}.csv")
    try:
        result.to_csv(path, index=False, encoding="utf-8-sig")
    except PermissionError:
        # Normalment el CSV està obert a Excel: es guarda amb l'hora al nom
        path = os.path.join(a.out, f"escaner_R_{datetime.now():%Y%m%d_%H%M%S}.csv")
        result.to_csv(path, index=False, encoding="utf-8-sig")
        print("[i] El CSV d'avui estava obert (Excel?); s'ha guardat amb un altre nom.")
    print(f"\nCSV guardat a {path}")

    if a.telegram:
        send_telegram(summary)


if __name__ == "__main__":
    main()
