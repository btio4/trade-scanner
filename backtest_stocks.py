#!/usr/bin/env python3
"""
backtest_stocks.py — Backtest del patró R (+ filtre de marcs alts) a l'S&P 500 + Nasdaq-100

Per a cada dia de l'historial, reprodueix el que l'escàner hauria mostrat aquell dia
(senyals en 1D i 1W amb l'estat dels marcs Y/6M/Q/M/W) i simula què hauria passat.
Guarda TOTS els senyals classificats (alineació amb els marcs alts), perquè l'anàlisi
posterior pugui comparar filtres sense tornar a descarregar res.

AVÍS: s'usen els components ACTUALS dels índexs -> biaix de supervivència (les accions
que van fallar o van sortir de l'índex no hi són). Els resultats són optimistes.

ÚS:  python backtest_stocks.py --years 12 --out-dir backtest
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd

import bt_core as bt
import strat_screener as s

LADDER, SIGNAL_TFS, BIG, MED = s.LADDER, s.SIGNAL_TFS, s.BIG, s.MED
HTF_TFS = ["Y", "6M", "Q", "M", "W"]
MAX_HOLD = {"D": 20, "W": 40}          # barres diàries
RETRO_WINDOW = {"D": 1, "W": 5}
WARMUP = 504                            # ~2 anys perquè els marcs Y/6M/Q tinguin historial
MIN_PRICE, MIN_DOLLAR_VOL = 5.0, 20e6


def stock_states(df: pd.DataFrame):
    """Estats de tots els marcs + ATR, avaluats a cada barra diària."""
    O, H, L, C = (df[c].to_numpy(float) for c in ["Open", "High", "Low", "Close"])
    n = len(df)
    idx = df.index
    nxt = pd.DatetimeIndex(idx + pd.offsets.BDay(1))
    states = {}
    for tf in HTF_TFS:
        key = s.tf_key(idx, tf)
        last_flag = s.tf_key(nxt, tf) != key
        states[tf] = bt.tf_states(O, H, L, C, key, last_flag)
    states["D"] = bt.tf_states(O, H, L, C, np.arange(n), np.ones(n, bool))
    atr_d = bt.atr_series(H, L, C)
    return (O, H, L, C), states, {"D": atr_d, "W": atr_d}


def download_history(tickers, period, chunk=100, min_rows=800):
    import yfinance as yf
    out = {}
    for i in range(0, len(tickers), chunk):
        part = tickers[i:i + chunk]
        data = None
        for attempt in range(3):
            try:
                data = yf.download(part, period=period, auto_adjust=True, group_by="ticker",
                                   threads=True, progress=False)
                if data is not None and len(data):
                    break
            except Exception as e:
                print(f"  [!] bloc {i // chunk + 1}: {e}")
            time.sleep(15 * (attempt + 1))
        got = 0
        for t in part:
            try:
                df = data[t] if len(part) > 1 else data
                df = bt.clean_ohlc(df[["Open", "High", "Low", "Close", "Volume"]].dropna())
                if len(df) >= min_rows:
                    out[t] = df
                    got += 1
            except Exception:
                continue
        print(f"  bloc {i // chunk + 1}/{(len(tickers) + chunk - 1) // chunk}: {got}/{len(part)} OK", flush=True)
        time.sleep(2)
    return out


def run(prices: dict, spx: set, ndx: set, modes, cost, k, seed):
    rng = np.random.default_rng(seed)
    trades, base, nsig = [], [], 0
    for n_done, (t, df) in enumerate(sorted(prices.items()), 1):
        (O, H, L, C), states, atr_at = stock_states(df)
        vol20 = pd.Series(df["Volume"].to_numpy(float)).rolling(20).mean().to_numpy()
        n = len(df)
        mask = (np.arange(n) >= WARMUP) & (np.arange(n) < n - 2) & (C >= MIN_PRICE) & (C * vol20 >= MIN_DOLLAR_VOL)
        sig, rows, brows = bt.process_asset(t, O, H, L, C, states, atr_at, mask, LADDER, SIGNAL_TFS, BIG, MED,
                                            modes, MAX_HOLD, RETRO_WINDOW, cost, k, rng)
        if sig.empty:
            continue
        dates = df.index
        for r in rows:
            r["date"] = dates[r["i"]].strftime("%Y-%m-%d")
            r["spx"], r["ndx"] = int(t in spx), int(t in ndx)
            if r.get("filled"):
                r["exit_date"] = dates[r["j_exit"]].strftime("%Y-%m-%d")
        for r in brows:
            r["date"] = dates[r["i"]].strftime("%Y-%m-%d")
        trades += rows
        base += brows
        nsig += len(sig)
        if n_done % 100 == 0:
            print(f"  {n_done}/{len(prices)} actius · {nsig} senyals", flush=True)
    return pd.DataFrame(trades), pd.DataFrame(base)


def save(trades, base, meta, out_dir, prefix):
    os.makedirs(out_dir, exist_ok=True)
    num = trades.select_dtypes("float").columns
    trades[num] = trades[num].round(5)
    trades.to_csv(os.path.join(out_dir, f"{prefix}_trades.csv.gz"), index=False, compression="gzip")
    if len(base):
        bnum = base.select_dtypes("float").columns
        base[bnum] = base[bnum].round(5)
        base.to_csv(os.path.join(out_dir, f"{prefix}_baseline.csv.gz"), index=False, compression="gzip")
    with open(os.path.join(out_dir, f"{prefix}_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--years", type=int, default=12)
    p.add_argument("--modes", default="open,close,retro")
    p.add_argument("--cost-bps", type=float, default=5.0, help="cost per costat en punts bàsics")
    p.add_argument("--baseline-k", type=int, default=2, help="trades aleatoris de control per senyal")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--limit", type=int, default=0, help="només els N primers actius (proves)")
    p.add_argument("--out-dir", default="backtest")
    a = p.parse_args()

    import scan_to_json as sj
    spx = set(sj.fetch_sp500())
    try:
        ndx = set(sj.fetch_nasdaq100())
    except Exception as e:
        print(f"[!] Nasdaq-100: {e}")
        ndx = set()
    universe = sorted(spx | ndx)
    if a.limit:
        universe = universe[:a.limit]
    print(f"{len(universe)} actius · {a.years} anys d'historial")
    prices = download_history(universe, f"{a.years}y")
    if len(prices) < 0.5 * len(universe):
        sys.exit(f"Només s'han baixat {len(prices)}/{len(universe)} actius.")

    modes = [m for m in a.modes.split(",") if m]
    trades, base = run(prices, spx, ndx, modes, a.cost_bps / 1e4, a.baseline_k, a.seed)
    meta = dict(kind="stocks", generated=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                universe=len(universe), downloaded=len(prices), years=a.years, modes=modes,
                cost_bps_per_side=a.cost_bps, max_hold=MAX_HOLD, retro_window=RETRO_WINDOW,
                warmup=WARMUP, baseline_k=a.baseline_k, seed=a.seed,
                first_date=min(df.index[0] for df in prices.values()).strftime("%Y-%m-%d"),
                last_date=max(df.index[-1] for df in prices.values()).strftime("%Y-%m-%d"),
                survivorship_bias=True, n_rows=int(len(trades)))
    save(trades, base, meta, a.out_dir, "stocks")
    print(f"OK: {len(trades)} files de trades, {len(base)} de control -> {a.out_dir}/")


if __name__ == "__main__":
    main()
