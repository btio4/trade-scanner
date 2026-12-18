# Backtest del patró R — futurs (XAUUSD, EURUSD, GBPUSD, US100, SPX500)

Generat: 2026-12-18T11:23:39Z · Dades: 2024-03-04 → 2026-12-18 · Costos: {'XAUUSD': 1.5, 'EURUSD': 0.5, 'GBPUSD': 0.7, 'US100': 1.0, 'SPX500': 1.0} bps/costat · Mode principal: **open** (entra a l'obertura següent)

> R = resultat / risc inicial. IC 95% per remostreig de mesos. ⚠ = menys de 30 trades. Obj/Estop/Temps = % de trades que acaben en cada sortida. MFE/MAE = excursió mitjana a favor/en contra, en R.
> **Mostra petita**: Yahoo només dona ~730 dies d'hores. US100/SPX500/XAUUSD usen futurs (NQ/ES/GC).

## 1. Tots els senyals (mode open)

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Tots | 13136 | 35% | **-0.216** | [-0.25, -0.18] | -1.06 | 0.73 | 34/65/0 | 4.9 | 0.94/0.76 |
| Marc 1H | 9675 | 34% | **-0.252** | [-0.29, -0.22] | -1.09 | 0.70 | 34/65/0 | 2.6 | 0.91/0.75 |
| Marc 4H | 2809 | 35% | **-0.113** | [-0.17, -0.05] | -1.04 | 0.85 | 34/65/1 | 7.2 | 1.05/0.79 |
| Marc D | 652 | 35% | **-0.130** | [-0.24, -0.03] | -0.99 | 0.81 | 33/64/4 | 30.0 | 0.93/0.79 |
| LONG | 6098 | 35% | **-0.232** | [-0.27, -0.19] | -1.06 | 0.71 | 34/65/1 | 5.0 | 0.91/0.76 |
| SHORT | 7038 | 34% | **-0.203** | [-0.26, -0.15] | -1.07 | 0.75 | 34/65/0 | 4.8 | 0.97/0.76 |

## 2. Mode d'entrada

| Mode | Senyals | Omplerts | % omplerts | R mitjà | IC 95% |
|---|---:|---:|---:|---:|---:|
| open | 13312 | 13136 | 99% | -0.216 | [-0.25, -0.18] |
| close | 13312 | 13312 | 100% | -0.212 | [-0.25, -0.18] |
| retro | 19083 | 5964 | 31% | -0.189 | [-0.24, -0.14] |

## 3. El filtre dels marcs alts (mode open)

Això és el que decideix si val la pena exigir alineació amb els marcs grans.

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| a favor (≥1 marc gran) | 1891 | 35% | **-0.208** | [-0.30, -0.10] | -1.07 | 0.74 | 35/65/0 | 3.9 | 0.93/0.75 |
| neutre (cap marc gran) | 8835 | 34% | **-0.219** | [-0.26, -0.18] | -1.06 | 0.73 | 34/65/1 | 5.3 | 0.95/0.77 |
| en contra (marc gran) | 2410 | 35% | **-0.215** | [-0.28, -0.15] | -1.07 | 0.73 | 35/65/0 | 4.2 | 0.94/0.76 |

Per nombre de marcs grans a favor (sense cap en contra):

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 marcs grans a favor | 8835 | 34% | **-0.219** | [-0.26, -0.18] | -1.06 | 0.73 | 34/65/1 | 5.3 | 0.95/0.77 |
| 1 marcs grans a favor | 1792 | 35% | **-0.211** | [-0.31, -0.09] | -1.07 | 0.74 | 35/65/0 | 3.9 | 0.93/0.75 |
| 2 marcs grans a favor | 99 | 32% | **-0.163** | [-0.52, +0.31] | -1.10 | 0.81 | 33/67/0 | 3.0 | 1.02/0.79 |

Marc mitjà en contra / a favor (sense marc gran en contra):

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Cap marc mitjà en contra | 9788 | 35% | **-0.206** | [-0.24, -0.16] | -1.06 | 0.74 | 35/65/1 | 5.4 | 0.96/0.76 |
| Algun marc mitjà en contra | 938 | 32% | **-0.327** | [-0.42, -0.24] | -1.11 | 0.62 | 32/68/0 | 2.2 | 0.83/0.76 |
| Algun marc mitjà a favor | 458 | 38% | **-0.186** | [-0.39, +0.02] | -1.09 | 0.77 | 39/61/0 | 2.2 | 0.92/0.71 |

## 4. Per R:R pla (mode open)

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| R:R 1–1,5 | 4714 | 44% | **-0.166** | [-0.20, -0.13] | -0.98 | 0.74 | 44/55/0 | 5.4 | 0.71/0.67 |
| R:R 1,5–2 | 2924 | 37% | **-0.194** | [-0.25, -0.14] | -1.06 | 0.74 | 37/63/0 | 4.7 | 0.88/0.75 |
| R:R 2–3 | 3037 | 29% | **-0.255** | [-0.30, -0.21] | -1.10 | 0.71 | 29/71/0 | 4.6 | 1.01/0.81 |
| R:R 3+ | 2461 | 20% | **-0.292** | [-0.39, -0.19] | -1.17 | 0.73 | 19/80/1 | 4.7 | 1.39/0.91 |

## 5. Estabilitat (mode open)

Per any:

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024 | 2666 | 34% | **-0.288** | [-0.38, -0.21] | -1.08 | 0.66 | 34/66/1 | 5.4 | 0.95/0.77 |
| 2025 | 5275 | 34% | **-0.203** | [-0.26, -0.14] | -1.06 | 0.75 | 34/65/0 | 4.8 | 0.96/0.77 |
| 2026 | 5195 | 35% | **-0.194** | [-0.23, -0.16] | -1.06 | 0.75 | 35/65/0 | 4.8 | 0.93/0.76 |

Dividit en el temps (tall: 2025-12-15 09:00). Les regles s'haurien de triar amb la primera part i validar-les a la segona:

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Primer 60% (en mostra) | 7721 | 34% | **-0.230** | [-0.28, -0.18] | -1.07 | 0.72 | 34/65/0 | 5.0 | 0.95/0.76 |
| Últim 40% (fora de mostra) | 5415 | 35% | **-0.197** | [-0.23, -0.16] | -1.06 | 0.75 | 35/65/0 | 4.9 | 0.93/0.76 |

## 6. Avantatge respecte d'entrar a l'atzar (mode open)

Control: per a cada senyal, trades en dates aleatòries del mateix actiu amb el mateix % d'estop i d'objectiu, la mateixa direcció i el mateix temps màxim. La diferència mesura si el MOMENT del senyal aporta alguna cosa (descomptant la tendència general del mercat i la geometria del trade).

| Grup | n | R senyal | R atzar | Diferència [IC 95%] | Veredicte |
|---|---:|---:|---:|---:|---|
| Tots els senyals | 13136 | -0.216 | -0.270 | **+0.054** [+0.02, +0.09] | ✔ avantatge |
| A favor (≥1 marc gran) | 1891 | -0.208 | -0.298 | **+0.090** [-0.01, +0.20] | sense avantatge clar |
| Neutre | 8835 | -0.219 | -0.253 | **+0.035** [-0.00, +0.07] | sense avantatge clar |
| En contra | 2410 | -0.215 | -0.309 | **+0.094** [+0.02, +0.17] | ✔ avantatge |
| Regles de l'escàner (a favor, sense contra, R:R ≥ 1,5) | 1187 | -0.226 | -0.287 | **+0.061** [-0.09, +0.22] | sense avantatge clar |

## 7. Les regles de l'escàner tal com són ara

(≥1 marc gran a favor, cap marc gran en contra, R:R ≥ 1,5)

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Totes | 1187 | 30% | **-0.226** | [-0.36, -0.07] | -1.10 | 0.75 | 30/70/0 | 3.7 | 1.06/0.81 |
| LONG | 529 | 28% | **-0.320** | [-0.47, -0.17] | -1.10 | 0.65 | 28/72/0 | 3.6 | 0.97/0.80 |
| SHORT | 658 | 31% | **-0.150** | [-0.34, +0.04] | -1.11 | 0.83 | 31/69/0 | 3.8 | 1.13/0.82 |
| Marc 1H | 925 | 30% | **-0.236** | [-0.39, -0.07] | -1.14 | 0.74 | 30/70/0 | 2.5 | 1.04/0.80 |
| Marc 4H | 231 | 29% | **-0.168** | [-0.36, +0.02] | -1.05 | 0.79 | 29/71/0 | 6.4 | 1.17/0.85 |
| Marc D | 31 | 19% | **-0.354** | [-0.83, +0.14] | -1.03 | 0.57 | 19/81/0 | 20.9 | 0.76/0.89 |

Fora de mostra (últim 40%):

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Regles escàner · últim 40% | 474 | 30% | **-0.222** | [-0.40, -0.02] | -1.10 | 0.75 | 30/70/0 | 3.7 | 1.01/0.79 |

## 8. Per actiu

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| EURUSD | 3051 | 36% | **-0.203** | [-0.25, -0.16] | -0.98 | 0.74 | 35/64/0 | 4.7 | 0.92/0.74 |
| GBPUSD | 2744 | 35% | **-0.306** | [-0.37, -0.25] | -1.08 | 0.64 | 35/65/0 | 5.3 | 0.93/0.77 |
| SPX500 | 2457 | 34% | **-0.228** | [-0.28, -0.17] | -1.09 | 0.72 | 34/66/0 | 4.9 | 0.97/0.77 |
| US100 | 2409 | 34% | **-0.169** | [-0.23, -0.11] | -1.06 | 0.78 | 34/65/0 | 4.8 | 0.92/0.78 |
| XAUUSD | 2475 | 34% | **-0.168** | [-0.23, -0.10] | -1.08 | 0.79 | 34/66/1 | 4.8 | 1.00/0.77 |

Regles de l'escàner per actiu:

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| EURUSD | 263 | 28% | **-0.342** | [-0.54, -0.16] | -1.10 | 0.63 | 28/72/0 | 3.6 | 0.97/0.79 |
| GBPUSD | 224 | 26% | **-0.440** | [-0.78, -0.07] | -1.12 | 0.58 | 26/74/0 | 3.9 | 1.04/0.80 |
| SPX500 | 225 | 31% | **-0.177** | [-0.42, +0.08] | -1.11 | 0.80 | 31/69/0 | 4.3 | 1.09/0.82 |
| US100 | 229 | 28% | **-0.230** | [-0.50, +0.04] | -1.09 | 0.73 | 28/72/0 | 4.1 | 1.00/0.88 |
| XAUUSD | 246 | 35% | **+0.051** | [-0.18, +0.29] | -1.09 | 1.07 | 35/65/0 | 3.0 | 1.21/0.78 |
