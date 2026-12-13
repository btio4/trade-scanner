#!/usr/bin/env python3
"""
backtest_futures.py — Backtest del patró R a XAUUSD, EURUSD, GBPUSD, US100 i SPX500

Mateixa lògica que futures_scan.py (velles ancorades a les 17:00 de Nova York, marcs
1W/1D/4H/1H, senyals a 1D/4H/1H), avaluada a cada barra d'1 hora de l'historial.
Yahoo només dona ~730 dies de dades horàries: la mostra és petita, sobretot a 1D.

ÚS:  python backtest_futures.py --out-dir backtest
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd

import bt_core as bt
import futures_scan as fs
from backtest_stocks import save

LADDER, SIGNAL_TFS = fs.TFS, fs.SIGNAL_TFS          # W, D, 4H, 1H  /  D, 4H, 1H
BIG, MED = ["W", "D"], ["4H"]
MAX_HOLD = {"1H": 24, "4H": 60, "D": 120}            # barres d'1 hora
RETRO_WINDOW = {"1H": 1, "4H": 4, "D": 24}
WARMUP = 400
COST_BPS = {"XAUUSD": 1.5, "EURUSD": 0.5, "GBPUSD": 0.7, "US100": 1.0, "SPX500": 1.0}   # per costat


def futures_states(d: pd.DataFrame):
    """d = resultat de futures_scan.prepare (índex desplaçat 17:00 NY -> 00:00)."""
    O, H, L, C = (d[c].to_numpy(float) for c in ["Open", "High", "Low", "Close"])
    sh = d.index
    states, atr_at = {}, {}
    for tf in LADDER:
        key_idx = fs.bucket_key(sh, tf)
        key = np.asarray(key_idx.values.astype("datetime64[ns]").astype("int64"))
        end = pd.DatetimeIndex(key_idx) + fs.DUR[tf]
        last_flag = np.asarray((sh + pd.Timedelta(hours=1)) >= end)
        st = bt.tf_states(O, H, L, C, key, last_flag)
        states[tf] = st
        atr_b = bt.atr_series(st["BH"], st["BL"], st["BC"])
        atr_at[tf] = atr_b[np.clip(st["kc"], 0, None)]
    return (O, H, L, C), states, atr_at


def run(frames: dict, modes, k, seed):
    rng = np.random.default_rng(seed)
    trades, base = [], []
    for name, df in frames.items():
        d = bt.clean_ohlc(fs.prepare(df))
        (O, H, L, C), states, atr_at = futures_states(d)
        n = len(d)
        mask = (np.arange(n) >= WARMUP) & (np.arange(n) < n - 2)
        sig, rows, brows = bt.process_asset(name, O, H, L, C, states, atr_at, mask, LADDER, SIGNAL_TFS, BIG, MED,
                                            modes, MAX_HOLD, RETRO_WINDOW, COST_BPS[name] / 1e4, k, rng)
        if sig.empty:
            continue
        # data real (UTC) de cada barra
        utc = (d.index - fs.SHIFT).tz_localize(fs.NY, ambiguous=True, nonexistent="shift_forward").tz_convert("UTC")
        for r in rows:
            r["date"] = utc[r["i"]].strftime("%Y-%m-%d %H:%M")
            if r.get("filled"):
                r["exit_date"] = utc[r["j_exit"]].strftime("%Y-%m-%d %H:%M")
        for r in brows:
            r["date"] = utc[r["i"]].strftime("%Y-%m-%d %H:%M")
        trades += rows
        base += brows
        print(f"  {name}: {len(sig)} senyals", flush=True)
    return pd.DataFrame(trades), pd.DataFrame(base)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--modes", default="open,close,retro")
    p.add_argument("--baseline-k", type=int, default=3)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--out-dir", default="backtest")
    a = p.parse_args()

    frames = {}
    for name, meta in fs.SYMBOLS.items():
        df, src = fs.download_hourly(meta["yf"])
        if df is None:
            print(f"[!] {name}: sense dades")
            continue
        print(f"{name}: {len(df)} barres d'1h de {src}")
        frames[name] = df
    if not frames:
        sys.exit("No s'ha pogut baixar cap actiu.")

    modes = [m for m in a.modes.split(",") if m]
    trades, base = run(frames, modes, a.baseline_k, a.seed)
    meta = dict(kind="futures", generated=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                assets=list(frames), modes=modes, cost_bps_per_side=COST_BPS, max_hold_hours=MAX_HOLD,
                retro_window=RETRO_WINDOW, warmup=WARMUP, baseline_k=a.baseline_k, seed=a.seed,
                first_date=min(df.index[0] for df in frames.values()).strftime("%Y-%m-%d"),
                last_date=max(df.index[-1] for df in frames.values()).strftime("%Y-%m-%d"),
                n_rows=int(len(trades)), note="Yahoo: ~730 dies d'hores; US100/SPX500/XAUUSD amb futurs (NQ/ES/GC)")
    save(trades, base, meta, a.out_dir, "futures")
    print(f"OK: {len(trades)} files de trades, {len(base)} de control -> {a.out_dir}/")


if __name__ == "__main__":
    main()
