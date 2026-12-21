#!/usr/bin/env python3
"""
Escàner SWING v1 (S&P 500 + Nasdaq-100) -> swing.json

Regles (només LLARGS, senyal al tancament diari, entrada l'endemà):
  1. Mercat: SPY per sobre de la seva mitjana de 200 sessions (si no, cap senyal).
  2. Tendència: tancament > MM50 > MM200.
  3. Momentum: rendiment de 6 mesos dins del 25% superior de l'univers.
  4. Retrocés: en les últimes sessions el mínim ha tocat la zona de la MM50.
  5. Senyal: la sessió tanca per sobre del màxim de la sessió anterior.
  6. Stop: sota el mínim del retrocés - 0,5 ATR. Objectiu: 2,5R. Sortida per temps: 15 sessions.

Paràmetres no tancats explícitament (ajustables a P): zona MM50 = 2%, finestra de
retrocés = 10 sessions, profunditat mínima del retrocés = 2%.
Eina d'ajuda a la decisió, no un consell financer.
"""
import argparse
import json
import os
from datetime import date
from io import StringIO

import numpy as np
import pandas as pd

from strat_screener import atr, download_prices, drop_current_day, load_universe

P = dict(mom_days=126, mom_top=0.25, zone=0.02, lookback=10, depth=0.02,
         stop_atr=0.5, rr=2.5, max_sessions=15, min_price=5.0, min_dollar_vol=20e6)


def nasdaq100() -> list:
    import requests
    r = requests.get("https://en.wikipedia.org/wiki/Nasdaq-100",
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    for t in pd.read_html(StringIO(r.text)):
        for col in ("Ticker", "Symbol"):
            if col in t.columns and len(t) > 80:
                return [s.replace(".", "-") for s in t[col].astype(str)]
    raise RuntimeError("Taula del Nasdaq-100 no trobada")


def earn_days(ticker: str):
    try:
        import yfinance as yf
        cal = yf.Ticker(ticker).calendar
        d = cal.get("Earnings Date") if isinstance(cal, dict) else None
        if d:
            n = (min(pd.to_datetime(x).date() for x in d) - date.today()).days
            return n if n >= 0 else None
    except Exception:
        pass
    return None


def prepare(df: pd.DataFrame):
    if len(df) < 210:
        return None
    close = float(df["Close"].iloc[-1])
    if close < P["min_price"] or close * float(df["Volume"].tail(20).mean()) < P["min_dollar_vol"]:
        return None
    c = df["Close"]
    return dict(df=df, s50=c.rolling(50).mean(), s200=c.rolling(200).mean(),
                ret6=close / float(c.iloc[-1 - P["mom_days"]]) - 1)


def signal(t: str, a: dict, thr: float):
    df, s50, s200 = a["df"], a["s50"], a["s200"]
    c, n = df["Close"], P["lookback"]
    close = float(c.iloc[-1])
    if not (close > s50.iloc[-1] > s200.iloc[-1]) or a["ret6"] < thr:
        return None
    if close <= float(df["High"].iloc[-2]):                       # ha de superar el màxim anterior
        return None
    win = df.iloc[-n:]
    if not (win["Low"] <= s50.iloc[-n:] * (1 + P["zone"])).any():  # ha tocat la zona de la MM50
        return None
    prev = df.iloc[-n - 1:-1]
    if float(c.iloc[-2]) > float(prev["Close"].max()) * (1 - P["depth"]):  # cal un retrocés real
        return None
    a14 = float(atr(df).iloc[-1])
    stop = float(win["Low"].min()) - P["stop_atr"] * a14
    risk = close - stop
    if not np.isfinite(risk) or risk <= 0:
        return None
    lst = lambda s: [None if pd.isna(v) else round(float(v), 2) for v in s.tail(120)]
    return dict(t=t, entry=round(close, 2), stop=round(stop, 2),
                target=round(close + P["rr"] * risk, 2), rr=P["rr"],
                ret6=round(a["ret6"] * 100, 1),
                exit_by=str((df.index[-1] + pd.offsets.BDay(P["max_sessions"] + 1)).date()),
                c=lst(c), m50=lst(s50), m200=lst(s200))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="swing.json")
    ap.add_argument("--drop-today", action="store_true",
                    help="ignora la vela d'avui (per defecte es llança després del tancament)")
    a = ap.parse_args()

    spx = load_universe("sp500")
    try:
        ndx = nasdaq100()
    except Exception as e:
        print(f"[!] Nasdaq-100 no disponible ({e}); només S&P 500.")
        ndx = []
    tickers = sorted(set(spx) | set(ndx) | {"SPY"})
    prices = download_prices(tickers)
    if a.drop_today:
        prices = drop_current_day(prices)
    spy = prices.get("SPY")
    if spy is None or len(spy) < 210:
        raise SystemExit("No hi ha dades de SPY.")
    market_ok = bool(spy["Close"].iloc[-1] > spy["Close"].rolling(200).mean().iloc[-1])

    prep = {t: p for t, df in prices.items() if t != "SPY" and (p := prepare(df)) is not None}
    thr = float(np.quantile([p["ret6"] for p in prep.values()], 1 - P["mom_top"])) if prep else 0
    signals = []
    if market_ok:
        for t, p in prep.items():
            s = signal(t, p, thr)
            if s:
                s["idx"] = [k for k, u in (("SPX", spx), ("NDX", ndx)) if t in u]
                s["earn"] = earn_days(t)
                signals.append(s)
    signals.sort(key=lambda s: -s["ret6"])

    out = dict(as_of=str(spy.index[-1].date()),
               stats=dict(universe=len(tickers) - 1, analyzed=len(prep), market_ok=market_ok,
                          mom_threshold=round(thr * 100, 1)),
               signals=signals)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(signals)} senyals · mercat {'OK' if market_ok else 'per sota MM200'} -> {a.out}")


if __name__ == "__main__":
    main()
