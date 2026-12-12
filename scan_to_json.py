#!/usr/bin/env python3
"""
scan_to_json.py — analitza S&P 500 + Nasdaq i escriu docs/data.json

Aquest script l'executa GitHub Actions cada nit després del tancament dels EUA.
Reutilitza la lògica del patró R de strat_screener.py, però NO aplica els filtres
d'alineació ni de capital: exporta TOTES les R amb els seus marcs alts, i és la
pàgina del mòbil qui filtra (marcs grans, longs/shorts, R:R...) i calcula les
accions segons el capital que posis al telèfon. Així el capital no surt mai del mòbil.

ÚS
    python scan_to_json.py                 # S&P 500 + Nasdaq-100
    python scan_to_json.py --nasdaq all    # S&P 500 + tot el Nasdaq (molt més lent)
    python scan_to_json.py --nasdaq none   # només S&P 500
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, time as dtime, timezone
from io import StringIO
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

import strat_screener as s

MIN_PRICE = 5.0
MIN_DOLLAR_VOL = 20e6
MIN_RR = 1.0               # la pàgina permet pujar-lo; aquí només s'exclou el que no té sentit
STOP_BUFFER_ATR = 0.1
WIKI_HEADERS = {"User-Agent": "Mozilla/5.0"}
CHART_CANDLES = {"D": 30, "W": 26}   # velles que es dibuixen a la targeta


# ----------------------------------------------------------------------------
# UNIVERS
# ----------------------------------------------------------------------------
def _wiki_tables(url: str) -> list:
    import requests
    r = requests.get(url, headers=WIKI_HEADERS, timeout=30)
    r.raise_for_status()
    return pd.read_html(StringIO(r.text))


def _clean(sym) -> str:
    return str(sym).strip().upper().replace(".", "-")


def fetch_sp500() -> list:
    table = _wiki_tables("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies")[0]
    return sorted({_clean(t) for t in table["Symbol"].tolist()})


def fetch_nasdaq100() -> list:
    for table in _wiki_tables("https://en.wikipedia.org/wiki/Nasdaq-100"):
        col = next((c for c in table.columns if str(c).strip() in ("Ticker", "Symbol")), None)
        if col is not None and 80 <= len(table) <= 130:
            return sorted({_clean(t) for t in table[col].tolist()})
    raise RuntimeError("No s'ha trobat la taula del Nasdaq-100")


def parse_nasdaq_listed(text: str) -> list:
    """Parseja nasdaqlisted.txt de nasdaqtrader.com i es queda amb accions normals."""
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("File Creation")]
    df = pd.read_csv(StringIO("\n".join(lines)), sep="|", dtype=str)
    df = df[df["Symbol"].notna()].copy()
    ok = (df["Test Issue"] == "N") & (df["ETF"] == "N")
    if "Financial Status" in df.columns:
        ok &= df["Financial Status"].fillna("N") == "N"
    name = df["Security Name"].fillna("")
    ok &= name.str.contains(r"Common Stock|Ordinary Shares|American Depositary|Class [A-C]", regex=True)
    ok &= ~name.str.contains(r"Warrant|Right|Unit|Preferred|Notes|Trust", regex=True)
    ok &= ~df["Symbol"].str.contains(r"[\$\.\^]", regex=True)
    return sorted({_clean(t) for t in df.loc[ok, "Symbol"]})


def fetch_nasdaq_all() -> list:
    import requests
    r = requests.get("https://www.nasdaqtrader.com/dynamic/symdir/nasdaqlisted.txt",
                     headers=WIKI_HEADERS, timeout=30)
    r.raise_for_status()
    return parse_nasdaq_listed(r.text)


# ----------------------------------------------------------------------------
# DADES
# ----------------------------------------------------------------------------
def download_chunked(tickers: list, chunk: int = 120, retries: int = 2) -> dict:
    """Baixa per blocs amb reintents: Yahoo pot limitar peticions des de servidors."""
    out = {}
    for i in range(0, len(tickers), chunk):
        part = tickers[i:i + chunk]
        best = {}
        for attempt in range(retries + 1):
            try:
                got = s.download_prices(part)
            except Exception as e:
                print(f"  [!] bloc {i // chunk + 1}: {e}")
                got = {}
            if len(got) > len(best):
                best = got
            if len(best) >= 0.5 * len(part):
                break
            wait = 20 * (attempt + 1)
            print(f"  [!] bloc {i // chunk + 1}: només {len(best)}/{len(part)}; reintent en {wait}s")
            time.sleep(wait)
        out.update(best)
        print(f"  bloc {i // chunk + 1}/{(len(tickers) + chunk - 1) // chunk}: {len(best)}/{len(part)} OK")
        time.sleep(2)
    return out


def drop_unconfirmed(prices: dict, now_et: datetime = None) -> dict:
    """Si el mercat dels EUA encara no ha tancat, ignora la vela d'avui (parcial)."""
    now_et = now_et or datetime.now(ZoneInfo("America/New_York"))
    if now_et.time() >= dtime(16, 15):
        return prices
    out = {}
    for t, df in prices.items():
        out[t] = df.iloc[:-1] if df.index[-1].date() == now_et.date() else df
    return out


def chart_candles(df: pd.DataFrame, tf: str, last_date: pd.Timestamp) -> dict:
    """Últimes velles del marc del senyal (OHLC), amb la posició de la vela 1 i la 2.
    Si la vela 3 encara es forma (setmana en curs), s'afegeix al final i es marca amb f=1."""
    tfdf = s.to_timeframe(df, tf)
    closed, forming = s.split_closed(tfdf, tf, last_date)
    keep = CHART_CANDLES[tf] - (1 if forming is not None else 0)
    rows = [[round(float(r.Open), 2), round(float(r.High), 2),
             round(float(r.Low), 2), round(float(r.Close), 2)]
            for r in closed.tail(keep).itertuples()]
    i2 = len(rows) - 1
    if forming is not None:
        rows.append([round(float(forming["Open"]), 2), round(float(forming["High"]), 2),
                     round(float(forming["Low"]), 2), round(float(forming["Close"]), 2)])
    return {"c": rows, "i1": i2 - 1, "i2": i2, "f": 1 if forming is not None else 0}


# ----------------------------------------------------------------------------
# SENYALS (sense filtres d'alineació ni de capital)
# ----------------------------------------------------------------------------
def collect_signals(ticker: str, df: pd.DataFrame) -> list:
    last_date = df.index[-1]
    close = float(df["Close"].iloc[-1])
    vol20 = float(df["Volume"].tail(20).mean())
    if close < MIN_PRICE or close * vol20 < MIN_DOLLAR_VOL:
        return []
    atr14 = float(s.atr(df).iloc[-1])
    if not np.isfinite(atr14) or atr14 <= 0:
        return []

    states = {tf: s.r_state(df, tf, last_date) for tf in s.LADDER}
    out = []
    for tf in s.SIGNAL_TFS:
        st = states[tf]
        if st["bias"] == 0 or not st["active"]:
            continue
        d = int(st["bias"])
        c1, c2 = st["c1"], st["c2"]
        buf = STOP_BUFFER_ATR * atr14
        entry = close
        if d == 1:
            stop, target = float(c2["Low"]) - buf, float(c1["High"])
            risk, reward = entry - stop, target - entry
        else:
            stop, target = float(c2["High"]) + buf, float(c1["Low"])
            risk, reward = stop - entry, entry - target
        if risk <= 0 or reward <= 0 or reward / risk < MIN_RR:
            continue
        htfs = s.LADDER[:s.LADDER.index(tf)]
        out.append({
            "t": ticker, "tf": tf, "d": d,
            "entry": round(entry, 2), "stop": round(stop, 2), "target": round(target, 2),
            "rr": round(reward / risk, 2),
            "l1": round(float(c1["Low"]), 2), "h1": round(float(c1["High"]), 2),
            "htf": {t: [int(states[t]["bias"]), bool(states[t]["active"])] for t in htfs},
            **chart_candles(df, tf, last_date),
        })
    return out


def earnings_days(ticker: str):
    try:
        import yfinance as yf
        cal = yf.Ticker(ticker).calendar
        dates = cal.get("Earnings Date") if isinstance(cal, dict) else None
        if dates:
            nxt = min(pd.to_datetime(x).date() for x in dates)
            delta = (nxt - datetime.now(timezone.utc).date()).days
            if 0 <= delta <= 30:
                return delta
    except Exception:
        pass
    return None


# ----------------------------------------------------------------------------
# PRINCIPAL
# ----------------------------------------------------------------------------
def build_payload(prices: dict, spx: set, ndx: set, universe_size: int,
                  with_earnings: bool = True, max_earnings: int = 150) -> dict:
    signals = []
    for t, df in prices.items():
        signals.extend(collect_signals(t, df))
    for sig in signals:
        sig["idx"] = [n for n, members in (("SPX", spx), ("NDX", ndx)) if sig["t"] in members]

    if with_earnings and signals:
        tickers = sorted({x["t"] for x in signals})[:max_earnings]
        days = {}
        for t in tickers:
            days[t] = earnings_days(t)
            time.sleep(0.3)
        for sig in signals:
            sig["earn"] = days.get(sig["t"])

    as_of = max(df.index[-1] for df in prices.values()).date().isoformat()
    return {
        "as_of": as_of,
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stats": {"universe": universe_size, "analyzed": len(prices)},
        "signals": sorted(signals, key=lambda x: (x["t"], x["tf"])),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--nasdaq", choices=["100", "all", "none"], default="100")
    p.add_argument("--out", default=os.path.join("docs", "data.json"))
    p.add_argument("--no-earnings", action="store_true")
    a = p.parse_args()

    print("Carregant univers...")
    spx = set(fetch_sp500())            # si falla, que peti: millor no publicar dades a mitges
    ndx = set()
    try:
        if a.nasdaq == "100":
            ndx = set(fetch_nasdaq100())
        elif a.nasdaq == "all":
            ndx = set(fetch_nasdaq_all())
    except Exception as e:
        print(f"[!] No s'ha pogut carregar el Nasdaq ({e}); continuo només amb l'S&P 500.")

    universe = sorted(spx | ndx)
    print(f"{len(universe)} actius (S&P 500: {len(spx)}, Nasdaq: {len(ndx)}). Descarregant...")
    prices = drop_unconfirmed(download_chunked(universe))

    if len(prices) < 0.5 * len(universe):
        sys.exit(f"Només s'han pogut baixar {len(prices)}/{len(universe)} actius. "
                 f"No es sobreescriu data.json.")

    payload = build_payload(prices, spx, ndx, len(universe), not a.no_earnings)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(f"OK: {len(payload['signals'])} senyals · dades fins {payload['as_of']} -> {a.out}")


if __name__ == "__main__":
    main()
