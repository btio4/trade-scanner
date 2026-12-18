# Backtest del patró R — accions (S&P 500 + Nasdaq-100)

Generat: 2026-12-18T11:22:42Z · Dades: 2014-12-18 → 2026-12-17 · Costos: 5.0 bps/costat · Mode principal: **open** (entra a l'obertura següent)

> R = resultat / risc inicial. IC 95% per remostreig de mesos. ⚠ = menys de 30 trades. Obj/Estop/Temps = % de trades que acaben en cada sortida. MFE/MAE = excursió mitjana a favor/en contra, en R.
> **Biaix de supervivència**: només s'hi inclouen els components actuals dels índexs; els resultats són optimistes.

## 1. Tots els senyals (mode open)

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Tots | 198543 | 37% | **-0.113** | [-0.13, -0.10] | -0.68 | 0.84 | 37/63/0 | 3.0 | 0.86/0.72 |
| Marc D | 152932 | 37% | **-0.139** | [-0.15, -0.12] | -0.63 | 0.80 | 37/63/0 | 2.0 | 0.79/0.71 |
| Marc W | 45611 | 36% | **-0.025** | [-0.06, +0.01] | -0.82 | 0.96 | 35/64/1 | 6.3 | 1.06/0.76 |
| LONG | 91711 | 41% | **-0.034** | [-0.07, +0.01] | -0.60 | 0.95 | 41/59/0 | 3.1 | 0.89/0.73 |
| SHORT | 106832 | 33% | **-0.181** | [-0.22, -0.14] | -0.72 | 0.75 | 33/67/0 | 2.8 | 0.83/0.72 |

## 2. Mode d'entrada

| Mode | Senyals | Omplerts | % omplerts | R mitjà | IC 95% |
|---|---:|---:|---:|---:|---:|
| open | 215501 | 198543 | 92% | -0.113 | [-0.13, -0.10] |
| close | 215501 | 215501 | 100% | -0.117 | [-0.13, -0.10] |
| retro | 261886 | 87512 | 33% | -0.096 | [-0.13, -0.06] |

## 3. El filtre dels marcs alts (mode open)

Això és el que decideix si val la pena exigir alineació amb els marcs grans.

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| a favor (≥1 marc gran) | 28951 | 35% | **-0.161** | [-0.20, -0.12] | -0.71 | 0.78 | 35/65/0 | 2.8 | 0.83/0.73 |
| neutre (cap marc gran) | 130145 | 37% | **-0.109** | [-0.13, -0.09] | -0.67 | 0.84 | 37/63/0 | 3.0 | 0.86/0.72 |
| en contra (marc gran) | 39447 | 38% | **-0.093** | [-0.12, -0.06] | -0.68 | 0.87 | 38/62/0 | 2.9 | 0.87/0.72 |

Per nombre de marcs grans a favor (sense cap en contra):

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 marcs grans a favor | 130145 | 37% | **-0.109** | [-0.13, -0.09] | -0.67 | 0.84 | 37/63/0 | 3.0 | 0.86/0.72 |
| 1 marcs grans a favor | 24607 | 35% | **-0.154** | [-0.19, -0.12] | -0.71 | 0.79 | 35/65/0 | 2.8 | 0.83/0.73 |
| 2 marcs grans a favor | 3936 | 34% | **-0.198** | [-0.27, -0.12] | -0.73 | 0.73 | 34/66/0 | 2.7 | 0.83/0.73 |
| 3 marcs grans a favor | 408 | 34% | **-0.248** | [-0.41, -0.09] | -0.70 | 0.66 | 35/65/0 | 2.6 | 0.75/0.75 |

Marc mitjà en contra / a favor (sense marc gran en contra):

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Cap marc mitjà en contra | 129912 | 36% | **-0.118** | [-0.14, -0.10] | -0.69 | 0.83 | 36/63/0 | 3.1 | 0.86/0.73 |
| Algun marc mitjà en contra | 29184 | 37% | **-0.118** | [-0.14, -0.09] | -0.64 | 0.83 | 37/62/0 | 2.4 | 0.82/0.71 |
| Algun marc mitjà a favor | 21217 | 36% | **-0.155** | [-0.19, -0.12] | -0.64 | 0.78 | 37/63/0 | 2.1 | 0.78/0.70 |

## 4. Per R:R pla (mode open)

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| R:R 1–1,5 | 74470 | 45% | **-0.076** | [-0.09, -0.06] | -0.42 | 0.86 | 45/54/0 | 3.0 | 0.64/0.61 |
| R:R 1,5–2 | 46118 | 38% | **-0.099** | [-0.12, -0.08] | -0.64 | 0.85 | 38/62/0 | 3.0 | 0.79/0.69 |
| R:R 2–3 | 43955 | 32% | **-0.135** | [-0.16, -0.11] | -0.77 | 0.83 | 31/68/0 | 2.9 | 0.94/0.77 |
| R:R 3+ | 34000 | 23% | **-0.187** | [-0.22, -0.15] | -0.94 | 0.82 | 23/76/0 | 3.0 | 1.32/0.97 |

## 5. Estabilitat (mode open)

Per any:

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2016 | 928 | 36% | **-0.211** | n/d | -0.88 | 0.73 | 36/63/0 | 4.0 | 0.98/0.82 |
| 2017 | 19543 | 35% | **-0.177** | [-0.22, -0.13] | -0.79 | 0.76 | 35/65/0 | 3.0 | 0.88/0.73 |
| 2018 | 19574 | 37% | **-0.094** | [-0.14, -0.04] | -0.73 | 0.87 | 37/63/0 | 2.9 | 0.90/0.73 |
| 2019 | 19427 | 37% | **-0.117** | [-0.16, -0.08] | -0.69 | 0.83 | 37/63/0 | 3.0 | 0.87/0.72 |
| 2020 | 17793 | 38% | **-0.088** | [-0.17, -0.00] | -0.58 | 0.87 | 38/62/0 | 3.1 | 0.83/0.71 |
| 2021 | 20550 | 37% | **-0.110** | [-0.14, -0.08] | -0.67 | 0.84 | 37/63/0 | 2.9 | 0.84/0.71 |
| 2022 | 19431 | 38% | **-0.078** | [-0.13, -0.02] | -0.59 | 0.88 | 38/62/0 | 2.8 | 0.83/0.72 |
| 2023 | 20505 | 37% | **-0.125** | [-0.17, -0.08] | -0.69 | 0.82 | 37/63/0 | 2.9 | 0.84/0.74 |
| 2024 | 20579 | 37% | **-0.121** | [-0.16, -0.09] | -0.69 | 0.83 | 36/63/0 | 3.0 | 0.85/0.72 |
| 2025 | 20663 | 37% | **-0.115** | [-0.14, -0.09] | -0.71 | 0.84 | 36/63/1 | 3.1 | 0.86/0.73 |
| 2026 | 19550 | 38% | **-0.097** | [-0.13, -0.06] | -0.62 | 0.86 | 37/62/1 | 2.9 | 0.85/0.73 |

Dividit en el temps (tall: 2022-12-13). Les regles s'haurien de triar amb la primera part i validar-les a la segona:

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Primer 60% (en mostra) | 116113 | 37% | **-0.113** | [-0.13, -0.09] | -0.68 | 0.84 | 37/63/0 | 2.9 | 0.86/0.72 |
| Últim 40% (fora de mostra) | 82430 | 37% | **-0.113** | [-0.13, -0.09] | -0.68 | 0.84 | 37/63/0 | 3.0 | 0.85/0.73 |

## 6. Avantatge respecte d'entrar a l'atzar (mode open)

Control: per a cada senyal, trades en dates aleatòries del mateix actiu amb el mateix % d'estop i d'objectiu, la mateixa direcció i el mateix temps màxim. La diferència mesura si el MOMENT del senyal aporta alguna cosa (descomptant la tendència general del mercat i la geometria del trade).

| Grup | n | R senyal | R atzar | Diferència [IC 95%] | Veredicte |
|---|---:|---:|---:|---:|---|
| Tots els senyals | 194754 | -0.111 | -0.143 | **+0.032** [+0.02, +0.05] | ✔ avantatge |
| A favor (≥1 marc gran) | 28408 | -0.157 | -0.157 | **+0.001** [-0.04, +0.04] | sense avantatge clar |
| Neutre | 127616 | -0.107 | -0.144 | **+0.037** [+0.02, +0.05] | ✔ avantatge |
| En contra | 38730 | -0.090 | -0.129 | **+0.039** [+0.01, +0.07] | ✔ avantatge |
| Regles de l'escàner (a favor, sense contra, R:R ≥ 1,5) | 17774 | -0.181 | -0.185 | **+0.003** [-0.04, +0.05] | sense avantatge clar |
| Regles de l'escàner, només LONG | 6161 | -0.059 | -0.097 | **+0.038** [-0.05, +0.14] | sense avantatge clar |

## 7. Les regles de l'escàner tal com són ara

(≥1 marc gran a favor, cap marc gran en contra, R:R ≥ 1,5)

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Totes | 18168 | 30% | **-0.186** | [-0.23, -0.14] | -0.80 | 0.77 | 30/70/0 | 2.8 | 0.95/0.80 |
| LONG | 6275 | 35% | **-0.063** | [-0.14, +0.02] | -0.75 | 0.92 | 35/65/0 | 3.0 | 1.02/0.80 |
| SHORT | 11893 | 27% | **-0.251** | [-0.31, -0.19] | -0.82 | 0.70 | 27/72/0 | 2.6 | 0.92/0.79 |
| Marc D | 13817 | 31% | **-0.214** | [-0.26, -0.17] | -0.76 | 0.74 | 31/69/0 | 1.9 | 0.89/0.79 |
| Marc W | 4351 | 28% | **-0.099** | [-0.18, -0.01] | -0.88 | 0.88 | 28/72/1 | 5.5 | 1.17/0.81 |

Fora de mostra (últim 40%):

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Regles escàner · últim 40% | 8527 | 31% | **-0.163** | [-0.23, -0.09] | -0.79 | 0.80 | 31/68/0 | 2.8 | 0.97/0.81 |

## 8. Per univers

| Grup | n | Encert | R mitjà | IC 95% | R mediana | PF | Obj/Estop/Temps % | Barres | MFE/MAE (R) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S&P 500 | 198543 | 37% | **-0.113** | [-0.13, -0.10] | -0.68 | 0.84 | 37/63/0 | 3.0 | 0.86/0.72 |
| Nasdaq-100 | 0 | | | | | | | | | |
