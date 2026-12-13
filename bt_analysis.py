#!/usr/bin/env python3
"""
bt_analysis.py — Resum del backtest (taules en Markdown + JSON)

  python bt_analysis.py --prefix stocks  --dir backtest
  python bt_analysis.py --prefix futures --dir backtest

Totes les mitjanes porten un interval de confiança del 95% obtingut remostrejant MESOS
(els senyals d'un mateix mes estan molt correlacionats: un mercat que cau fa saltar molts
estops alhora), de manera que és més honest que un interval "normal".
"""
import argparse
import json
import os

import numpy as np
import pandas as pd

B = 2000
SMALL_N = 30


# ----------------------------------------------------------------------------
# ESTADÍSTICA
# ----------------------------------------------------------------------------
def cluster_ci(values: np.ndarray, clusters: np.ndarray, seed=0):
    """Mitjana i IC 95% remostrejant clústers (mesos)."""
    if len(values) == 0:
        return np.nan, np.nan, np.nan
    codes, uniq = pd.factorize(clusters)
    k = len(uniq)
    sums = np.bincount(codes, weights=values, minlength=k)
    cnts = np.bincount(codes, minlength=k).astype(float)
    mean = values.mean()
    if k < 3:
        return mean, np.nan, np.nan
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    boot = sums[idx].sum(1) / cnts[idx].sum(1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return mean, lo, hi


def profit_factor(R):
    gain, loss = R[R > 0].sum(), -R[R < 0].sum()
    return gain / loss if loss > 0 else np.inf if gain > 0 else np.nan


def describe(df: pd.DataFrame, seed=0) -> dict:
    R = df["R"].to_numpy(float)
    n = len(R)
    if n == 0:
        return dict(n=0)
    mean, lo, hi = cluster_ci(R, df["month"].to_numpy(), seed)
    kind = df["kind"]
    return dict(n=n, win=float((R > 0).mean()), avgR=float(mean), lo=float(lo), hi=float(hi),
                medR=float(np.median(R)), pf=float(profit_factor(R)),
                tgt=float(kind.isin(["target", "target_gap"]).mean()),
                stp=float(kind.isin(["stop", "stop_gap"]).mean()),
                tim=float(kind.isin(["time", "data_end"]).mean()),
                bars=float(df["bars"].mean()), mfe=float(df["mfe"].mean()), mae=float(df["mae"].mean()))


def fmt_row(label, d, extra=None):
    if d["n"] == 0:
        return f"| {label} | 0 |" + " |" * 9
    flag = " ⚠" if d["n"] < SMALL_N else ""
    ci = f"[{d['lo']:+.2f}, {d['hi']:+.2f}]" if np.isfinite(d["lo"]) else "n/d"
    pf = "∞" if np.isinf(d["pf"]) else f"{d['pf']:.2f}"
    return (f"| {label}{flag} | {d['n']} | {d['win']*100:.0f}% | **{d['avgR']:+.3f}** | {ci} | {d['medR']:+.2f} | {pf} | "
            f"{d['tgt']*100:.0f}/{d['stp']*100:.0f}/{d['tim']*100:.0f} | {d['bars']:.1f} | {d['mfe']:.2f}/{d['mae']:.2f} |")


HEAD = ("| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |\n"
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")


def table(groups: dict, seed=0) -> str:
    return HEAD + "\n" + "\n".join(fmt_row(k, describe(v, seed)) for k, v in groups.items())


def classify(df):
    """Classe d'alineació amb els marcs grans."""
    cls = np.where(df["big_op"] > 0, "en contra (marc gran)",
          np.where(df["big_al"] >= 1, "a favor (≥1 marc gran)", "neutre (cap marc gran)"))
    return pd.Series(cls, index=df.index)


# ----------------------------------------------------------------------------
# CÀRREGA
# ----------------------------------------------------------------------------
def load(prefix, d):
    t = pd.read_csv(os.path.join(d, f"{prefix}_trades.csv.gz"))
    bp = os.path.join(d, f"{prefix}_baseline.csv.gz")
    b = pd.read_csv(bp) if os.path.exists(bp) else pd.DataFrame()
    with open(os.path.join(d, f"{prefix}_meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    t["month"] = t["date"].str[:7]
    t["year"] = t["date"].str[:4]
    t["align"] = classify(t)
    if len(b):
        b["month"] = b["date"].str[:7]
    return t, b, meta


def with_baseline(f: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    """Afegeix la R mitjana del control aleatori de cada senyal (mateix actiu, marc, mode)."""
    if b.empty:
        return f.assign(base_R=np.nan)
    bm = (b.groupby(["ticker", "sig_i", "tf", "mode"])["R"].mean().rename("base_R").reset_index()
          .rename(columns={"sig_i": "i"}))
    return f.merge(bm, on=["ticker", "i", "tf", "mode"], how="left")


def delta_line(label, f):
    g = f.dropna(subset=["base_R"])
    if len(g) < 5:
        return f"| {label} | {len(g)} | n/d | n/d | n/d | n/d |"
    delta = (g["R"] - g["base_R"]).to_numpy()
    m, lo, hi = cluster_ci(delta, g["month"].to_numpy(), 1)
    sig = "✔ avantatge" if lo > 0 else ("✘ pitjor" if hi < 0 else "sense avantatge clar")
    return (f"| {label}{' ⚠' if len(g) < SMALL_N else ''} | {len(g)} | {g['R'].mean():+.3f} | {g['base_R'].mean():+.3f} | "
            f"**{m:+.3f}** [{lo:+.2f}, {hi:+.2f}] | {sig} |")


# ----------------------------------------------------------------------------
# INFORME
# ----------------------------------------------------------------------------
def report(prefix, d):
    t, b, meta = load(prefix, d)
    stocks = prefix == "stocks"
    filled = t[t["filled"] == True].copy()                      # noqa: E712
    modes = [m for m in meta["modes"] if (filled["mode"] == m).any()]
    main_mode = "open" if "open" in modes else modes[0]
    out, res = [], {}
    P = out.append

    P(f"# Backtest del patró R — {'accions (S&P 500 + Nasdaq-100)' if stocks else 'futurs (XAUUSD, EURUSD, GBPUSD, US100, SPX500)'}")
    P(f"\nGenerat: {meta['generated']} · Dades: {meta.get('first_date', '?')} → {meta.get('last_date', '?')} · "
      f"Costos: {meta['cost_bps_per_side']} bps/costat · Mode principal: **{main_mode}** (entra a l'obertura següent)\n")
    P("> R = resultat / risc inicial. IC 95% per remostreig de mesos. ⚠ = menys de 30 trades. "
      "Obj/Estop/Temps = % de trades que acaben en cada sortida. MFE/MAE = excursió mitjana a favor/en contra, en R.")
    if stocks:
        P("> **Biaix de supervivència**: només s'hi inclouen els components actuals dels índexs; els resultats són optimistes.")
    else:
        P("> **Mostra petita**: Yahoo només dona ~730 dies d'hores. US100/SPX500/XAUUSD usen futurs (NQ/ES/GC).")

    # 1) global per marc i direcció
    m = filled[filled["mode"] == main_mode]
    P(f"\n## 1. Tots els senyals (mode {main_mode})\n")
    groups = {"Tots": m}
    for tf in sorted(m["tf"].unique()):
        groups[f"Marc {tf}"] = m[m["tf"] == tf]
    for dd, name in [(1, "LONG"), (-1, "SHORT")]:
        groups[name] = m[m["d"] == dd]
    P(table(groups))
    res["overall"] = {k: describe(v) for k, v in groups.items()}

    # 2) mode d'entrada
    P("\n## 2. Mode d'entrada\n")
    P("| Mode | Senyals | Omplerts | % omplerts | R mitjà | IC 95% |\n|---|---:|---:|---:|---:|---:|")
    for mo in modes:
        allm = t[t["mode"] == mo]; f_ = allm[allm["filled"] == True]       # noqa: E712
        dsc = describe(f_)
        ci = f"[{dsc['lo']:+.2f}, {dsc['hi']:+.2f}]" if dsc["n"] and np.isfinite(dsc["lo"]) else "n/d"
        P(f"| {mo} | {len(allm)} | {len(f_)} | {len(f_) / max(1, len(allm)) * 100:.0f}% | "
          f"{dsc.get('avgR', float('nan')):+.3f} | {ci} |")

    # 3) filtre de marcs alts
    P(f"\n## 3. El filtre dels marcs alts (mode {main_mode})\n")
    P("Això és el que decideix si val la pena exigir alineació amb els marcs grans.\n")
    groups = {k: m[m["align"] == k] for k in ["a favor (≥1 marc gran)", "neutre (cap marc gran)", "en contra (marc gran)"]}
    P(table(groups))
    res["align"] = {k: describe(v) for k, v in groups.items()}
    P("\nPer nombre de marcs grans a favor (sense cap en contra):\n")
    g2 = {f"{n} marcs grans a favor": m[(m["big_op"] == 0) & (m["big_al"] == n)] for n in sorted(m["big_al"].unique())}
    P(table(g2))
    P("\nMarc mitjà en contra / a favor (sense marc gran en contra):\n")
    base = m[m["big_op"] == 0]
    P(table({"Cap marc mitjà en contra": base[base["med_op"] == 0], "Algun marc mitjà en contra": base[base["med_op"] > 0],
             "Algun marc mitjà a favor": base[base["med_al"] > 0]}))

    # 4) R:R
    P(f"\n## 4. Per R:R pla (mode {main_mode})\n")
    bins = pd.cut(m["rr"], [0, 1.5, 2, 3, 100], labels=["1–1,5", "1,5–2", "2–3", "3+"], right=False)
    P(table({f"R:R {k}": m[bins == k] for k in bins.cat.categories}))

    # 5) estabilitat temporal
    P(f"\n## 5. Estabilitat (mode {main_mode})\n")
    P("Per any:\n")
    P(table({y: m[m["year"] == y] for y in sorted(m["year"].unique())}))
    cut = np.sort(m["date"].unique())[int(len(m["date"].unique()) * 0.6)]
    P(f"\nDividit en el temps (tall: {cut}). Les regles s'haurien de triar amb la primera part i validar-les a la segona:\n")
    P(table({"Primer 60% (en mostra)": m[m["date"] < cut], "Últim 40% (fora de mostra)": m[m["date"] >= cut]}))

    # 6) avantatge respecte de l'atzar
    P(f"\n## 6. Avantatge respecte d'entrar a l'atzar (mode {main_mode})\n")
    P("Control: per a cada senyal, trades en dates aleatòries del mateix actiu amb el mateix % d'estop i d'objectiu, "
      "la mateixa direcció i el mateix temps màxim. La diferència mesura si el MOMENT del senyal aporta alguna cosa "
      "(descomptant la tendència general del mercat i la geometria del trade).\n")
    P("| Grup | n | R senyal | R atzar | Diferència [IC 95%] | Veredicte |\n|---|---:|---:|---:|---:|---|")
    mb = with_baseline(m, b)
    rules = {"Tots els senyals": mb,
             "A favor (≥1 marc gran)": mb[mb["align"] == "a favor (≥1 marc gran)"],
             "Neutre": mb[mb["align"] == "neutre (cap marc gran)"],
             "En contra": mb[mb["align"] == "en contra (marc gran)"],
             "Regles de l'escàner (a favor, sense contra, R:R ≥ 1,5)":
                 mb[(mb["big_op"] == 0) & (mb["big_al"] >= 1) & (mb["rr"] >= 1.5)]}
    if stocks:
        rules["Regles de l'escàner, només LONG"] = rules["Regles de l'escàner (a favor, sense contra, R:R ≥ 1,5)"].query("d == 1")
    for k, v in rules.items():
        P(delta_line(k, v))
    res["delta"] = {k: (float((v["R"] - v["base_R"]).dropna().mean()) if v["base_R"].notna().any() else None) for k, v in rules.items()}

    # 7) regles de l'escàner
    rs = m[(m["big_op"] == 0) & (m["big_al"] >= 1) & (m["rr"] >= 1.5)]
    P("\n## 7. Les regles de l'escàner tal com són ara\n")
    P("(≥1 marc gran a favor, cap marc gran en contra, R:R ≥ 1,5)\n")
    g7 = {"Totes": rs, "LONG": rs[rs["d"] == 1], "SHORT": rs[rs["d"] == -1]}
    for tf in sorted(rs["tf"].unique()):
        g7[f"Marc {tf}"] = rs[rs["tf"] == tf]
    P(table(g7))
    P("\nFora de mostra (últim 40%):\n")
    P(table({"Regles escàner · últim 40%": rs[rs["date"] >= cut]}))
    res["scanner_rules"] = {k: describe(v) for k, v in g7.items()}

    # 8) per actiu (futurs) o per índex (accions)
    if stocks:
        P("\n## 8. Per univers\n")
        P(table({"S&P 500": m[m["spx"] == 1], "Nasdaq-100": m[m["ndx"] == 1]}))
    else:
        P("\n## 8. Per actiu\n")
        P(table({a: m[m["ticker"] == a] for a in sorted(m["ticker"].unique())}))
        P("\nRegles de l'escàner per actiu:\n")
        P(table({a: rs[rs["ticker"] == a] for a in sorted(rs["ticker"].unique())}))

    md = "\n".join(out) + "\n"
    with open(os.path.join(d, f"{prefix}_report.md"), "w", encoding="utf-8") as f:
        f.write(md)
    with open(os.path.join(d, f"{prefix}_summary.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=lambda o: None if isinstance(o, float) and np.isnan(o) else o)
    return md


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", required=True, choices=["stocks", "futures"])
    ap.add_argument("--dir", default="backtest")
    a = ap.parse_args()
    print(report(a.prefix, a.dir))
