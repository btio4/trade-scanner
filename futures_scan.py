#!/usr/bin/env python3
"""
futures_scan.py — Patró R a XAUUSD, EURUSD, GBPUSD, US100 i SPX500  ->  futures.json

Marcs: 1W, 1D, 4H i 1H. El senyal d'operació surt de 1D, 4H o 1H; els marcs
superiors fan de filtre de direcció (1W i 1D = "grans", 4H = "mitjà"), igual que
a la pestanya d'accions. 1W només serveix de context i de filtre.

VELLES (com FX/CFD amb tancament a Nova York)
  Les velles es construeixen a partir de dades d'1 hora, ancorades a les 17:00 de
  Nova York: el dia FX va de 17:00 a 17:00 NY, la setmana de diumenge 17:00 a
  divendres 17:00 NY, i les velles de 4H comencen a 17, 21, 01, 05, 09 i 13 NY
  (l'estàndard de TradingView i de la majoria de brokers MT4/MT5).

DADES (Yahoo Finance via yfinance)
  XAUUSD -> XAUUSD=X (si falla, GC=F) · EURUSD -> EURUSD=X · GBPUSD -> GBPUSD=X
  US100  -> NQ=F (futur Nasdaq-100)    · SPX500 -> ES=F (futur S&P 500)
  Els futurs de GC/NQ/ES poden diferir uns punts del CFD del teu broker.

Només velles CONFIRMADES per decidir el patró. La vela en curs només serveix per
comprovar que el senyal segueix actiu i per dibuixar-la (buida) al gràfic.

ÚS:  python futures_scan.py --out futures.json
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd

import strat_screener as s

NY = "America/New_York"
SHIFT = pd.Timedelta(hours=7)          # 17:00 NY -> 00:00 del "temps desplaçat"
DUR = {"1H": pd.Timedelta(hours=1), "4H": pd.Timedelta(hours=4),
       "D": pd.Timedelta(days=1), "W": pd.Timedelta(days=5)}   # W: dilluns 00:00 + 5d = divendres 17:00 NY
TFS = ["W", "D", "4H", "1H"]           # de gran a petit
SIGNAL_TFS = ["D", "4H", "1H"]
CHART_CANDLES = 30
MIN_RR = 1.0
STOP_BUFFER_ATR = 0.1

SYMBOLS = {
    "XAUUSD": {"yf": ["XAUUSD=X", "GC=F"], "dp": 2, "tv": "OANDA:XAUUSD"},
    "EURUSD": {"yf": ["EURUSD=X"], "dp": 5, "tv": "OANDA:EURUSD"},
    "GBPUSD": {"yf": ["GBPUSD=X"], "dp": 5, "tv": "OANDA:GBPUSD"},
    "US100": {"yf": ["NQ=F"], "dp": 2, "tv": "OANDA:NAS100USD"},
    "SPX500": {"yf": ["ES=F"], "dp": 2, "tv": "OANDA:SPX500USD"},
}


# ----------------------------------------------------------------------------
# DADES
# ----------------------------------------------------------------------------
def download_hourly(candidates: list, retries: int = 2):
    import yfinance as yf
    for sym in candidates:
        tries = retries + 1 if sym == candidates[-1] else 2      # si hi ha símbol de reserva, no insisteixis tant
        for attempt in range(tries):
            try:
                df = yf.Ticker(sym).history(period="730d", interval="1h", auto_adjust=False)
                if df is not None and len(df) >= 500:
                    return df, sym
            except Exception as e:
                print(f"  [!] {sym}: {e}")
            time.sleep(5 * (attempt + 1))
        print(f"  [!] {sym}: dades insuficients; provo el següent")
    return None, None


# ----------------------------------------------------------------------------
# VELLES ANCORADES A LES 17:00 NY
# ----------------------------------------------------------------------------
def prepare(df: pd.DataFrame) -> pd.DataFrame:
    """Índex = hora desplaçada (hora de NY de paret + 7h), naïf, perquè 17:00 NY sigui 00:00."""
    d = df[["Open", "High", "Low", "Close"]].dropna().copy()
    idx = d.index
    if idx.tz is None:
        idx = idx.tz_localize("UTC")
    d.index = idx.tz_convert(NY).tz_localize(None) + SHIFT
    d = d[~d.index.duplicated(keep="last")].sort_index()
    # Fora de sessió: Yahoo hi afegeix de vegades un últim tic a les 17:00 NY de divendres
    # (dissabte en temps desplaçat). Es descarta tot el que cau en dissabte/diumenge desplaçat,
    # perquè no es converteixi en una vela diària o de 4H fantasma.
    return d[d.index.dayofweek < 5]


def shifted_now(now_utc) -> pd.Timestamp:
    return pd.Timestamp(now_utc).tz_convert(NY).tz_localize(None) + SHIFT


def bucket_key(sh: pd.DatetimeIndex, tf: str):
    if tf == "1H":
        return sh.floor("h")
    if tf == "4H":
        return sh.floor("4h")
    day = sh.floor("D")
    if tf == "D":
        return day
    return day - pd.to_timedelta(sh.dayofweek, unit="D")      # W: dilluns


def frames_for(d: pd.DataFrame, tf: str, now_sh: pd.Timestamp):
    """(velles tancades, vela en formació o None) per a un marc."""
    g = d.groupby(bucket_key(d.index, tf)).agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last"})
    g["end"] = g.index + DUR[tf]
    closed = g[g["end"] <= now_sh]
    forming = g[g["end"] > now_sh]
    return closed, (forming.iloc[-1] if len(forming) else None)


# ----------------------------------------------------------------------------
# PATRÓ R
# ----------------------------------------------------------------------------
def r_state(closed: pd.DataFrame, forming) -> dict:
    if len(closed) < 2:
        return dict(bias=0, active=False)
    c1, c2 = closed.iloc[-2], closed.iloc[-1]
    bias = s.detect_r(c1, c2)
    if bias == 0:
        return dict(bias=0, active=False)
    active = True
    if forming is not None:
        if bias == 1:
            active = forming["High"] < c1["High"] and forming["Low"] >= c2["Low"]
        else:
            active = forming["Low"] > c1["Low"] and forming["High"] <= c2["High"]
    return dict(bias=bias, active=bool(active), c1=c1, c2=c2)


def chart_candles(closed: pd.DataFrame, forming, dp: int) -> dict:
    keep = CHART_CANDLES - (1 if forming is not None else 0)
    rows = [[round(float(r.Open), dp), round(float(r.High), dp),
             round(float(r.Low), dp), round(float(r.Close), dp)]
            for r in closed.tail(keep).itertuples()]
    i2 = len(rows) - 1
    if forming is not None:
        rows.append([round(float(forming["Open"]), dp), round(float(forming["High"]), dp),
                     round(float(forming["Low"]), dp), round(float(forming["Close"]), dp)])
    return {"c": rows, "i1": i2 - 1, "i2": i2, "f": 1 if forming is not None else 0}


def end_to_utc_iso(end_sh: pd.Timestamp) -> str:
    wall = end_sh - SHIFT
    t = pd.Timestamp(wall).tz_localize(NY, ambiguous=True, nonexistent="shift_forward")
    return t.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def analyze_symbol(name: str, meta: dict, src: str, df: pd.DataFrame, now_utc) -> tuple:
    dp = meta["dp"]
    d = prepare(df)
    now_sh = shifted_now(now_utc)
    fr = {tf: frames_for(d, tf, now_sh) for tf in TFS}
    states = {tf: r_state(*fr[tf]) for tf in TFS}
    price = float(d["Close"].iloc[-1])
    last_bar_utc = (d.index[-1] - SHIFT).tz_localize(NY, ambiguous=True, nonexistent="shift_forward") \
        .tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")

    overview = {"t": name, "src": src, "dp": dp, "price": round(price, dp), "last": last_bar_utc,
                "tf": {tf: [int(states[tf]["bias"]), bool(states[tf]["active"])] for tf in TFS}}

    signals = []
    for tf in SIGNAL_TFS:
        st = states[tf]
        if st["bias"] == 0 or not st["active"]:
            continue
        closed, forming = fr[tf]
        dirn = int(st["bias"])
        c1, c2 = st["c1"], st["c2"]
        atr_v = float(s.atr(closed).iloc[-1])
        if not np.isfinite(atr_v) or atr_v <= 0:
            continue
        buf = STOP_BUFFER_ATR * atr_v
        if dirn == 1:
            stop, target = float(c2["Low"]) - buf, float(c1["High"])
            risk, reward = price - stop, target - price
        else:
            stop, target = float(c2["High"]) + buf, float(c1["Low"])
            risk, reward = stop - price, price - target
        if risk <= 0 or reward <= 0 or reward / risk < MIN_RR:
            continue
        htfs = TFS[:TFS.index(tf)]
        signals.append({
            "t": name, "tf": tf, "d": dirn, "dp": dp, "tv": meta["tv"], "src": src,
            "entry": round(price, dp), "stop": round(stop, dp), "target": round(target, dp),
            "rr": round(reward / risk, 2),
            "l1": round(float(c1["Low"]), dp), "h1": round(float(c1["High"]), dp),
            "ts": end_to_utc_iso(c2["end"]),
            "htf": {t: [int(states[t]["bias"]), bool(states[t]["active"])] for t in htfs},
            **chart_candles(closed, forming, dp),
        })
    return overview, signals


# ----------------------------------------------------------------------------
# PRINCIPAL
# ----------------------------------------------------------------------------
def build_payload(frames: dict, now_utc) -> dict:
    """frames: {nom: (df_horari, símbol_yahoo)}"""
    overview, signals = [], []
    for name, (df, src) in frames.items():
        ov, sg = analyze_symbol(name, SYMBOLS[name], src, df, now_utc)
        overview.append(ov)
        signals.extend(sg)
    return {
        "generated": pd.Timestamp(now_utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stats": {"universe": len(SYMBOLS), "analyzed": len(frames)},
        "overview": overview,
        "signals": signals,
    }


def write_if_changed(payload: dict, path: str) -> bool:
    strip = lambda p: {k: v for k, v in (p or {}).items() if k != "generated"}
    old = None
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                old = json.load(f)
        except Exception:
            old = None
    if old is not None and strip(old) == strip(payload):
        print("Sense canvis des de l'última execució; no s'escriu res.")
        return False
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    return True


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="futures.json")
    a = p.parse_args()

    frames = {}
    for name, meta in SYMBOLS.items():
        df, src = download_hourly(meta["yf"])
        if df is None:
            print(f"[!] {name}: no s'han pogut baixar dades.")
            continue
        print(f"{name}: {len(df)} velles d'1h de {src}")
        frames[name] = (df, src)
    if not frames:
        sys.exit("No s'ha pogut baixar cap actiu. No es sobreescriu el fitxer.")

    payload = build_payload(frames, datetime.now(timezone.utc))
    if write_if_changed(payload, a.out):
        print(f"OK: {len(payload['signals'])} senyals en {len(frames)} actius -> {a.out}")


if __name__ == "__main__":
    main()
