#!/usr/bin/env python3
"""
Backtest swing: tendència + momentum (només longs, accions S&P 500 + Nasdaq-100).

Regles (totes amb dades de tancament diari; ordre l'endemà a l'obertura):
  Filtre de mercat : SPY tanca per sobre de la mitjana de 200 sessions.
  Filtre d'acció   : tancament > SMA200 i > SMA50, força relativa (rendiment
                     de 126 sessions) dins el 20% millor de l'univers,
                     liquiditat mínima (volum mitjà en $ de 50 sessions).
  Triggers         : "pullback"  -> en els últims 5 dies ha tocat la SMA20 i avui
                                    tanca per sobre de la SMA20 i del màxim d'ahir.
                     "breakout"  -> tanca per sobre del màxim de 55 dies amb
                                    volum > 1,5x la mitjana de 50 dies.
                     "tots_dos"  -> qualsevol dels dos.
  Stop             : mínim de les últimes 10 sessions (distància mínima 1,5 ATR,
                     si és més de 4 ATR no s'opera).
  Sortides         : "objectiu" -> 2R amb ordre límit (+ sortida a 40 dies)
                     "trailing" -> stop que puja al mínim de 10 sessions (un cop
                     al dia, al tancament).
  Risc             : 2% del compte per operació, màxim 3 posicions, posició
                     màxima = compte / 3 (accions fraccionades).
  Costos           : 1 EUR per ordre + slippage/spread per banda (3 escenaris).

Hipòtesis conservadores: si en una mateixa vela es toquen stop i objectiu, es
compta l'stop. Si hi ha gap per sota de l'stop, se surt a l'obertura.

Límits que cal tenir presents:
  * L'univers és el d'AVUI (biaix de supervivència: no hi ha les accions que
    han sortit de l'índex). Els resultats són una mica optimistes.
  * Les dades de yfinance són gratuïtes i poden tenir errors.
  * Fixa't sobretot en el període "prova" (dades que no s'han fet servir per
    decidir les regles) i en l'escenari de costos "alt".

Ús:
  python backtest_swing.py                    # univers des de Wikipedia
  python backtest_swing.py --tickers t.txt    # llista pròpia (un tiquer per línia)
  python backtest_swing.py --synthetic        # prova del codi amb dades inventades
"""
import argparse
import os
import sys
from io import StringIO

import numpy as np
import pandas as pd

# ----------------------------- paràmetres -----------------------------
CAPITAL = 600.0
RISK_PCT = 0.02
MAX_POS = 3
FEE = 1.0              # EUR per ordre (entrada i sortida)
MIN_POS_VALUE = 50.0   # no s'obren posicions més petites que això (EUR)
TARGET_R = 2.0
MAX_HOLD = 40          # sessions (només en sortida a objectiu)
START_DATA = "2013-01-01"
TEST_FROM = "2023-01-01"   # a partir d'aquí: període de "prova"
WARMUP = 210               # sessions necessàries per a les mitjanes
COSTS = {"baix": 0.0005, "mig": 0.0025, "alt": 0.005}  # per banda
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


# ------------------------------- dades --------------------------------
def get_universe(path):
    if path:
        with open(path) as f:
            return [t.strip().upper() for t in f if t.strip()]
    import requests
    hdr = {"User-Agent": "Mozilla/5.0"}
    found = set()
    pages = [
        ("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies", "Symbol"),
        ("https://en.wikipedia.org/wiki/Nasdaq-100", "Ticker"),
    ]
    for url, col in pages:
        try:
            html = requests.get(url, headers=hdr, timeout=30).text
            for t in pd.read_html(StringIO(html)):
                if col in t.columns:
                    found.update(t[col].astype(str).str.replace(".", "-", regex=False))
                    break
        except Exception as e:  # noqa: BLE001
            print("Avís: no s'ha pogut llegir", url, e)
    if not found:
        sys.exit("No s'ha pogut obtenir l'univers. Usa --tickers llista.txt")
    return sorted(found)


def load_prices(tickers, cache):
    if os.path.exists(cache):
        return pd.read_pickle(cache)
    import yfinance as yf
    raw = yf.download(tickers + ["SPY"], start=START_DATA, auto_adjust=True,
                      progress=False, threads=True)
    data = {f: raw[f].dropna(axis=1, how="all")
            for f in ["Open", "High", "Low", "Close", "Volume"]}
    pd.to_pickle(data, cache)
    return data


def synthetic(n_t=80, n_d=3000, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2013-01-01", periods=n_d)
    mkt = rng.normal(0.0004, 0.01, n_d)
    cols = ["T%03d" % i for i in range(n_t)] + ["SPY"]
    fields = {k: {} for k in ["Open", "High", "Low", "Close", "Volume"]}
    for c in cols:
        beta = 1.0 if c == "SPY" else rng.uniform(0.6, 1.5)
        drift = 0.0 if c == "SPY" else rng.normal(0.0002, 0.0003)
        noise = 0.0 if c == "SPY" else 0.015
        r = beta * mkt + rng.normal(drift, noise, n_d) if noise else beta * mkt
        close = 100 * np.exp(np.cumsum(r))
        op = np.r_[close[0], close[:-1]] * (1 + rng.normal(0, 0.003, n_d))
        hi = np.maximum(op, close) * (1 + np.abs(rng.normal(0, 0.006, n_d)))
        lo = np.minimum(op, close) * (1 - np.abs(rng.normal(0, 0.006, n_d)))
        fields["Open"][c], fields["High"][c] = op, hi
        fields["Low"][c], fields["Close"][c] = lo, close
        fields["Volume"][c] = rng.uniform(2e6, 8e6, n_d)
    return {k: pd.DataFrame(v, index=idx) for k, v in fields.items()}


# ----------------------------- indicadors -----------------------------
def prepare(d):
    spy = d["Close"]["SPY"]
    stocks = [c for c in d["Close"].columns if c != "SPY"]
    O, H, L, C, V = (d[k][stocks] for k in ["Open", "High", "Low", "Close", "Volume"])

    sma20, sma50, sma200 = (C.rolling(n).mean() for n in (20, 50, 200))
    tr = np.maximum(H - L, np.maximum((H - C.shift()).abs(), (L - C.shift()).abs()))
    atr = tr.rolling(14).mean()
    low10 = L.rolling(10).min()
    hh55 = H.rolling(55).max().shift(1)
    vol50 = V.rolling(50).mean()
    dvol50 = (C * V).rolling(50).mean()
    rs = C.pct_change(126).rank(axis=1, pct=True)

    uptrend = (C > sma200) & (C > sma50)
    liquid = dvol50 > 20e6
    base = (uptrend & (rs >= 0.8) & liquid).to_numpy()
    mkt_ok = (spy > spy.rolling(200).mean()).reindex(C.index).fillna(False)
    base = base & mkt_ok.to_numpy()[:, None]

    touched = L.rolling(5).min() <= sma20
    confirm = (C > sma20) & (C > H.shift(1))
    sig_pb = base & (touched & confirm).to_numpy()
    sig_bo = base & ((C > hh55) & (V > 1.5 * vol50)).to_numpy()

    return dict(
        dates=C.index, tickers=list(C.columns),
        O=O.to_numpy(), H=H.to_numpy(), L=L.to_numpy(), C=C.to_numpy(),
        atr=atr.to_numpy(), low10=low10.to_numpy(), rs=rs.to_numpy(),
        sig_pb=sig_pb, sig_bo=sig_bo, spy=spy.reindex(C.index).to_numpy(),
    )


# ------------------------------ simulació -----------------------------
def run(P, trigger, exit_mode, cost):
    dates, tick = P["dates"], P["tickers"]
    O, H, L, C = P["O"], P["H"], P["L"], P["C"]
    atr, low10, rs = P["atr"], P["low10"], P["rs"]
    sig = {"pullback": P["sig_pb"], "breakout": P["sig_bo"],
           "tots_dos": P["sig_pb"] | P["sig_bo"]}[trigger]

    n = len(dates)
    cash = CAPITAL
    pos, trades = [], []
    eq = np.full(n, np.nan)
    pending = np.array([], dtype=int)

    def close_pos(p, i, px_raw, reason):
        nonlocal cash
        net = px_raw * (1 - cost)
        cash += p["sh"] * net - FEE
        pnl = p["sh"] * (net - p["entry"]) - 2 * FEE
        trades.append(dict(
            ticker=tick[p["j"]], entrada=dates[p["i0"]].date(), sortida=dates[i].date(),
            entry=round(p["entry"], 4), sortida_preu=round(net, 4),
            accions=round(p["sh"], 4), risc_eur=round(p["risk"], 2),
            pnl_eur=round(pnl, 2), R=round(pnl / p["risk"], 3), motiu=reason))
        pos.remove(p)

    for i in range(n):
        # (a) entrades pendents (senyal del tancament d'ahir, obertura d'avui)
        if i > 0 and len(pending) and len(pos) < MAX_POS:
            equity = cash + sum(p["sh"] * p["last"] for p in pos)
            held = {p["j"] for p in pos}
            for j in pending:
                if len(pos) >= MAX_POS:
                    break
                if j in held or np.isnan(O[i, j]):
                    continue
                a, sl = atr[i - 1, j], low10[i - 1, j]
                if np.isnan(a) or np.isnan(sl) or O[i, j] <= sl:
                    continue
                entry = O[i, j] * (1 + cost)
                dist = max(entry - sl, 1.5 * a)
                if dist > 4 * a:
                    continue
                sh = RISK_PCT * equity / dist
                max_val = min(equity / MAX_POS, cash - FEE)
                if sh * entry > max_val:
                    sh = max_val / entry
                if sh * entry < MIN_POS_VALUE:
                    continue
                cash -= sh * entry + FEE
                pos.append(dict(j=j, sh=sh, entry=entry, stop=entry - dist,
                                target=entry + TARGET_R * dist, risk=sh * dist,
                                i0=i, last=entry))
                held.add(j)

        # (b) stops i objectius durant la sessió d'avui
        for p in pos[:]:
            j = p["j"]
            o, h, l = O[i, j], H[i, j], L[i, j]
            if np.isnan(o):
                continue
            if o <= p["stop"]:
                close_pos(p, i, o, "stop (gap)")
            elif l <= p["stop"]:
                close_pos(p, i, p["stop"], "stop")
            elif exit_mode == "objectiu" and h >= p["target"]:
                close_pos(p, i, max(o, p["target"]), "objectiu")

        # (c) final de sessió: preu, trailing, sortida per temps
        for p in pos[:]:
            j = p["j"]
            c = C[i, j]
            if np.isnan(c):
                continue
            p["last"] = c
            if exit_mode == "trailing":
                s = low10[i, j]
                if not np.isnan(s) and p["stop"] < s < c:
                    p["stop"] = s
            elif i - p["i0"] >= MAX_HOLD:
                close_pos(p, i, c, "temps")

        eq[i] = cash + sum(p["sh"] * p["last"] for p in pos)

        # (d) senyals nous (s'executaran demà)
        if i >= WARMUP:
            idx = np.nonzero(sig[i])[0]
            pending = idx[np.argsort(-rs[i, idx])] if len(idx) else idx
        else:
            pending = np.array([], dtype=int)

    for p in pos[:]:  # tanca el que quedi obert al final
        last = np.nanmax(np.where(np.isnan(C[:, p["j"]]), -1, np.arange(n)))
        close_pos(p, int(last), C[int(last), p["j"]], "fi de dades")

    return pd.DataFrame(trades), eq


# ------------------------------- mètriques ----------------------------
def trade_stats(t):
    if t.empty:
        return dict(operacions=0, encerts_pct=np.nan, R_mitjana=np.nan,
                    factor_benefici=np.nan, pnl_eur=0.0)
    w, l = t[t.pnl_eur > 0], t[t.pnl_eur <= 0]
    loss = abs(l.pnl_eur.sum())
    return dict(operacions=len(t), encerts_pct=round(100 * len(w) / len(t), 1),
                R_mitjana=round(t.R.mean(), 3),
                factor_benefici=round(w.pnl_eur.sum() / loss, 2) if loss else np.inf,
                pnl_eur=round(t.pnl_eur.sum(), 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers")
    ap.add_argument("--synthetic", action="store_true")
    args = ap.parse_args()
    os.makedirs(OUT_DIR, exist_ok=True)

    if args.synthetic:
        data = synthetic()
    else:
        tickers = get_universe(args.tickers)
        print("Univers:", len(tickers), "tiquers")
        data = load_prices(tickers, os.path.join(OUT_DIR, "prices.pkl"))
    P = prepare(data)
    dates = P["dates"]
    start = WARMUP
    spy = P["spy"]
    spy_ret = 100 * (spy[-1] / spy[start] - 1)
    print("Dades: %s -> %s, %d accions" % (dates[0].date(), dates[-1].date(), len(P["tickers"])))

    rows = []
    for trigger in ["pullback", "breakout", "tots_dos"]:
        for exit_mode in ["objectiu", "trailing"]:
            for cname, c in COSTS.items():
                t, eq = run(P, trigger, exit_mode, c)
                e = eq[start:]
                peak = np.maximum.accumulate(e)
                maxdd = 100 * (e / peak - 1).min()
                if len(t):
                    t["entrada"] = pd.to_datetime(t["entrada"])
                    t.to_csv(os.path.join(OUT_DIR, "trades_%s_%s_%s.csv" % (trigger, exit_mode, cname)),
                             index=False)
                    ins = t[t.entrada < TEST_FROM]
                    oos = t[t.entrada >= TEST_FROM]
                else:
                    ins = oos = t
                base = dict(trigger=trigger, sortida=exit_mode, costos=cname,
                            final_eur=round(e[-1], 1),
                            rend_pct=round(100 * (e[-1] / CAPITAL - 1), 1),
                            maxDD_pct=round(maxdd, 1))
                for lab, sub in [("tot", t), ("entrenam", ins), ("prova", oos)]:
                    for k, v in trade_stats(sub).items():
                        base["%s_%s" % (lab, k)] = v
                rows.append(base)

    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(OUT_DIR, "resultats.csv"), index=False)

    cols = ["trigger", "sortida", "costos", "rend_pct", "maxDD_pct",
            "tot_operacions", "tot_R_mitjana",
            "entrenam_R_mitjana", "prova_operacions", "prova_encerts_pct",
            "prova_R_mitjana", "prova_factor_benefici"]
    lines = ["# Backtest swing: tendència + momentum", "",
             "Compte inicial: %d EUR. Risc %.0f%% per operació, màx. %d posicions."
             % (CAPITAL, 100 * RISK_PCT, MAX_POS),
             "Període entrenament: fins %s. Prova: des de %s." % (TEST_FROM, TEST_FROM),
             "SPY comprar i mantenir (mateix període): %+.1f%%" % spy_ret, "",
             "R_mitjana = guany mitjà per operació en múltiples del risc, ja amb costos.",
             "Cal que sigui clarament positiva a 'prova' i a l'escenari de costos 'alt'.", "",
             res[cols].to_markdown(index=False)
             if hasattr(res, "to_markdown") and _has_tabulate() else res[cols].to_string(index=False)]
    text = "\n".join(lines)
    with open(os.path.join(OUT_DIR, "resultats.md"), "w") as f:
        f.write(text)
    print(text)


def _has_tabulate():
    try:
        import tabulate  # noqa: F401
        return True
    except ImportError:
        return False


if __name__ == "__main__":
    main()
