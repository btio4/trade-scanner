"""
bt_core.py — Motor del backtest del patró R (accions i futurs)

Reutilitza EXACTAMENT la definició del patró de strat_screener.py / futures_scan.py,
però vectoritzada perquè pugui avaluar cada barra de l'historial. En cada barra
només es fa servir informació disponible fins a aquella barra (sense mirar el futur);
els tests ho comproven (invariància davant de truncar les dades).

CONVENCIONS DE LA SIMULACIÓ (conservadores)
  · Un senyal neix al tancament de la barra i.
  · Entrada:  "close"  -> al tancament de la barra i (com mostra l'escàner)
              "open"   -> a l'obertura de la barra següent (no s'opera si ja és fora d'estop/objectiu)
              "retro"  -> ordre límit al 50% de la vela 2 (retrocés), vàlida unes barres
  · Sortida: estop o objectiu (extrem contrari de la vela 1). Si en una mateixa barra
    es toquen els dos, es compta l'ESTOP. Si la barra obre més enllà de l'estop o de
    l'objectiu, es surt a l'obertura (gap). Sortida per temps a --max-hold barres.
  · Costos: un % per costat aplicat al preu d'entrada i de sortida.
  · R = resultat / risc inicial (distància entrada-estop).
  · Un sol trade obert per (actiu, marc, mode d'entrada).
"""

import math

import numpy as np
import pandas as pd

import strat_screener as s

STOP_BUFFER_ATR = 0.1
MIN_RR = 1.0


def clean_ohlc(df: pd.DataFrame) -> pd.DataFrame:
    """Dades de Yahoo: índex únic i ordenat, sense preus <= 0 i amb màxim/mínim coherents."""
    d = df.copy()
    if getattr(d.index, "tz", None) is not None:
        d.index = d.index.tz_localize(None)
    d = d[~d.index.duplicated(keep="last")].sort_index()
    d = d[(d[["Open", "High", "Low", "Close"]] > 0).all(axis=1)]
    d["High"] = d[["High", "Open", "Close"]].max(axis=1)
    d["Low"] = d[["Low", "Open", "Close"]].min(axis=1)
    return d


# ----------------------------------------------------------------------------
# PATRÓ R I ESTATS PER MARC (vectoritzat)
# ----------------------------------------------------------------------------
def r_bias(h1, l1, h2, l2, c2):
    """+1 R alcista, -1 R baixista, 0 res (mateixa regla que detect_r)."""
    inside = (c2 >= l1) & (c2 <= h1)
    bull = inside & (l2 < l1) & (h2 <= h1)
    bear = inside & (h2 > h1) & (l2 >= l1)
    return np.where(bull, 1, np.where(bear, -1, 0)).astype(np.int8)


def tf_states(O, H, L, C, key, last_flag):
    """
    Estat del patró R d'un marc, avaluat a CADA barra base com si l'escàner s'hagués
    executat al seu tancament.

    key        : clau de període de cada barra (no decreixent)
    last_flag  : True si la barra i és l'última del seu període (el període queda tancat)
    """
    key = np.asarray(key)
    n = len(key)
    change = np.r_[True, key[1:] != key[:-1]]
    b = np.cumsum(change) - 1
    starts = np.flatnonzero(change)
    ends = np.r_[starts[1:] - 1, n - 1]
    BO, BC = O[starts], C[ends]
    BH, BL = np.maximum.reduceat(H, starts), np.minimum.reduceat(L, starts)
    runH = pd.Series(H).groupby(b).cummax().to_numpy()
    runL = pd.Series(L).groupby(b).cummin().to_numpy()

    kc = np.where(last_flag, b, b - 1)                 # índex de la darrera vela tancada
    valid = kc >= 1
    c2i = np.clip(kc, 1, None)
    c1i = c2i - 1
    h1, l1, h2, l2, cl2 = BH[c1i], BL[c1i], BH[c2i], BL[c2i], BC[c2i]
    bias = np.where(valid, r_bias(h1, l1, h2, l2, cl2), 0).astype(np.int8)

    forming = ~np.asarray(last_flag)
    act_bull = (runH < h1) & (runL >= l2)
    act_bear = (runL > l1) & (runH <= h2)
    active = np.where(bias == 0, False, np.where(forming, np.where(bias == 1, act_bull, act_bear), True))
    return dict(bias=bias, active=active, h1=h1, l1=l1, h2=h2, l2=l2, kc=kc, b=b,
                BO=BO, BH=BH, BL=BL, BC=BC)


def atr_series(H, L, C, n=14):
    return s.atr(pd.DataFrame({"High": H, "Low": L, "Close": C})).to_numpy()


# ----------------------------------------------------------------------------
# CONSTRUCCIÓ DE SENYALS
# ----------------------------------------------------------------------------
def build_signals(states, atr_at, C, mask, ladder, signal_tfs, big, med):
    """DataFrame amb tots els senyals (sense filtres d'alineació: es classifiquen)."""
    frames = []
    for tf in signal_tfs:
        st = states[tf]
        d_all = st["bias"].astype(int)
        sel = mask & (d_all != 0) & st["active"] & np.isfinite(atr_at[tf])
        idx = np.flatnonzero(sel)
        if len(idx) == 0:
            continue
        d = d_all[idx]
        buf = STOP_BUFFER_ATR * atr_at[tf][idx]
        entry = C[idx]
        h1, l1, h2, l2 = st["h1"][idx], st["l1"][idx], st["h2"][idx], st["l2"][idx]
        stop = np.where(d == 1, l2 - buf, h2 + buf)
        target = np.where(d == 1, h1, l1)
        risk = np.where(d == 1, entry - stop, stop - entry)
        reward = np.where(d == 1, target - entry, entry - target)
        ok = (risk > 0) & (reward > 0)
        rr = np.where(ok, reward / np.where(risk > 0, risk, 1), 0)
        ok &= rr >= MIN_RR
        if not ok.any():
            continue

        htfs = ladder[:ladder.index(tf)]
        eff = {t: np.where(states[t]["active"], states[t]["bias"], 0).astype(int)[idx] for t in htfs}
        big_al = sum((eff[t] == d).astype(int) for t in htfs if t in big) if any(t in big for t in htfs) else np.zeros(len(idx), int)
        big_op = sum((eff[t] == -d).astype(int) for t in htfs if t in big) if any(t in big for t in htfs) else np.zeros(len(idx), int)
        med_al = sum((eff[t] == d).astype(int) for t in htfs if t in med) if any(t in med for t in htfs) else np.zeros(len(idx), int)
        med_op = sum((eff[t] == -d).astype(int) for t in htfs if t in med) if any(t in med for t in htfs) else np.zeros(len(idx), int)

        df = pd.DataFrame({
            "i": idx, "tf": tf, "d": d, "entry": entry, "stop": stop, "target": target,
            "rr": rr, "risk_pct": risk / entry, "reward_pct": reward / entry,
            "big_al": big_al, "big_op": big_op, "med_al": med_al, "med_op": med_op,
            "h1": h1, "l1": l1, "h2": h2, "l2": l2,
        })
        for t in ladder:
            df[f"s_{t}"] = eff[t] if t in eff else 0
        frames.append(df[ok])
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True).sort_values(["tf", "i"]).reset_index(drop=True)


# ----------------------------------------------------------------------------
# SIMULACIÓ D'UN TRADE
# ----------------------------------------------------------------------------
def simulate(O, H, L, C, i, d, mode, stop, target, max_hold, cost, lim=None, lim_window=1, plan_risk=None):
    """Retorna dict amb el resultat, o None si no hi ha entrada.

    plan_risk: risc (en preu) fixat en el moment del senyal. La R es mesura respecte d'aquest
    valor, no del risc real després d'un gap d'obertura (que pot ser minúscul i fer explotar la R).
    Si és None, s'usa el risc real d'entrada."""
    n = len(C)
    entry, fresh = None, False
    if mode == "close":
        entry, first = float(C[i]), i + 1
    elif mode == "open":
        if i + 1 >= n:
            return None
        entry, first, fresh = float(O[i + 1]), i + 1, True
    elif mode == "retro":
        if lim is None:
            return None
        first = None
        for j in range(i + 1, min(n, i + 1 + lim_window)):
            if d == 1 and L[j] <= lim:
                entry, first, fresh = float(O[j]) if O[j] <= lim else float(lim), j, True
                break
            if d == -1 and H[j] >= lim:
                entry, first, fresh = float(O[j]) if O[j] >= lim else float(lim), j, True
                break
        if entry is None:
            return None
    else:
        raise ValueError(mode)
    if first >= n:
        return None
    if d == 1 and (entry <= stop or entry >= target):
        return None
    if d == -1 and (entry >= stop or entry <= target):
        return None

    actual_risk = abs(entry - stop)
    risk = float(plan_risk) if plan_risk else actual_risk          # denominador de la R
    reward = abs(target - entry)
    last = min(n - 1, first + max_hold - 1)
    mfe = mae = 0.0
    exit_px = kind = j_exit = None

    for j in range(first, last + 1):
        o, h, l = float(O[j]), float(H[j]), float(L[j])
        if not (fresh and j == first):
            if d == 1:
                if o <= stop:
                    exit_px, kind = o, "stop_gap"
                elif o >= target:
                    exit_px, kind = o, "target_gap"
            else:
                if o >= stop:
                    exit_px, kind = o, "stop_gap"
                elif o <= target:
                    exit_px, kind = o, "target_gap"
            if exit_px is not None:
                j_exit = j
                break
        if d == 1:
            hit_s, hit_t = l <= stop, h >= target
        else:
            hit_s, hit_t = h >= stop, l <= target
        if hit_s:
            exit_px, kind, j_exit = stop, "stop", j
            mae = max(mae, actual_risk / risk)
            break
        if hit_t:
            exit_px, kind, j_exit = target, "target", j
            mfe = max(mfe, reward / risk)
            break
        if d == 1:
            mfe, mae = max(mfe, (h - entry) / risk), max(mae, (entry - l) / risk)
        else:
            mfe, mae = max(mfe, (entry - l) / risk), max(mae, (h - entry) / risk)

    if exit_px is None:
        j_exit = last
        exit_px = float(C[last])
        kind = "time" if last == first + max_hold - 1 else "data_end"

    pnl = d * (exit_px - entry) - cost * (entry + exit_px)
    return dict(entry_px=entry, exit_px=exit_px, j_entry=first, j_exit=j_exit,
                bars=j_exit - first + 1, kind=kind, R=pnl / risk, R_act=pnl / actual_risk, mfe=mfe, mae=mae)


def run_signals(O, H, L, C, sig, modes, max_hold, cost, retro_window, ticker="", lim_col=None):
    """Simula tots els senyals d'un actiu en tots els modes d'entrada (un trade obert per marc/mode)."""
    rows = []
    busy = {}
    for r in sig.itertuples(index=False):
        i, tf, d = int(r.i), r.tf, int(r.d)
        for mode in modes:
            if i < busy.get((tf, mode), -1):
                continue
            lim = None
            if mode == "retro":
                mid = (r.h2 + r.l2) / 2.0
                if (d == 1 and r.stop < mid < r.entry) or (d == -1 and r.entry < mid < r.stop):
                    lim = mid
            plan = abs(r.entry - r.stop) if mode in ("close", "open") else None
            res = simulate(O, H, L, C, i, d, mode, r.stop, r.target, max_hold[tf], cost,
                           lim=lim, lim_window=retro_window[tf], plan_risk=plan)
            row = dict(ticker=ticker, i=i, tf=tf, d=d, mode=mode, rr=r.rr, risk_pct=r.risk_pct,
                       reward_pct=r.reward_pct, big_al=r.big_al, big_op=r.big_op,
                       med_al=r.med_al, med_op=r.med_op)
            for k in sig.columns:
                if k.startswith("s_"):
                    row[k] = getattr(r, k)
            if res is None:
                row.update(filled=False)
            else:
                row.update(filled=True, **res)
                busy[(tf, mode)] = res["j_exit"]
            rows.append(row)
    return rows


def run_baseline(O, H, L, C, sig, modes, max_hold, cost, eligible, k, rng, ticker=""):
    """
    Control: per a cada senyal, k trades en dates ALEATÒRIES del mateix actiu amb la mateixa
    geometria (mateix % d'estop i d'objectiu, mateixa direcció i mateix temps màxim).
    Mesura si el MOMENT del senyal aporta alguna cosa respecte de comprar/vendre a l'atzar.
    """
    rows = []
    n = len(C)
    for r in sig.itertuples(index=False):
        hold = max_hold[r.tf]
        pool = eligible[eligible < n - 2 - hold]
        if len(pool) == 0:
            continue
        for mode in modes:
            if mode == "retro":
                continue
            for i0 in rng.choice(pool, size=min(k, len(pool)), replace=False):
                px = float(C[i0])
                stop = px * (1 - r.d * r.risk_pct)
                target = px * (1 + r.d * r.reward_pct)
                res = simulate(O, H, L, C, int(i0), int(r.d), mode, stop, target, hold, cost,
                               plan_risk=abs(px - stop))
                if res is not None:
                    rows.append(dict(ticker=ticker, sig_i=int(r.i), tf=r.tf, d=int(r.d), mode=mode,
                                     i=int(i0), R=res["R"], kind=res["kind"]))
    return rows


def process_asset(ticker, O, H, L, C, states, atr_at, mask, ladder, signal_tfs, big, med,
                  modes, max_hold, retro_window, cost, k, rng):
    """Senyals -> trades (tots els modes) + trades de control aleatoris."""
    sig = build_signals(states, atr_at, C, mask, ladder, signal_tfs, big, med)
    if sig.empty:
        return sig, [], []
    rows = run_signals(O, H, L, C, sig, modes, max_hold, cost, retro_window, ticker)
    base = run_baseline(O, H, L, C, sig, modes, max_hold, cost, np.flatnonzero(mask), k, rng, ticker) if k > 0 else []
    return sig, rows, base
