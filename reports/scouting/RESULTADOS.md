# Resultados — Scouting de ERL


*Generado automáticamente por `python run_all.py` (modo `real`).*

## Cobertura

- Temporada analizada: **2026**; candidatos de ERL con ≥ 15 partidas: **676** (fiabilidad alta: 416, media: 260).
- Referentes de LEC con muestra suficiente: **58**.

## Ajuste por nivel de liga (cruces en EMEA Masters)

| Liga | Fuerza (logit) | Partidas cruzadas | Coeficiente |
|---|---|---|---|
| AL | -1.15 | 211 | 0.48 |
| EBL | -2.19 | 198 | 0.20 |
| ESLOL | -2.47 | 74 | 0.15 |
| GLL | -1.59 | 88 | 0.34 |
| HLL | -1.99 | 184 | 0.24 |
| HM | -2.12 | 224 | 0.21 |
| LES | -0.66 | 312 | 0.68 |
| LFL | -0.13 | 651 | 0.94 |
| LIT | -1.79 | 208 | 0.29 |
| LPLOL | -2.39 | 198 | 0.17 |
| LVP SL | -1.15 | 88 | 0.48 |
| NLC | -1.19 | 283 | 0.47 |
| PGN | -1.35 | 29 | 0.41 |
| PRM | -0.67 | 554 | 0.68 |
| RL | -1.75 | 200 | 0.30 |
| ROL | -2.06 | 122 | 0.23 |
| TCL | -0.93 | 307 | 0.56 |
| UL | -1.06 | 158 | 0.52 |

## Validación histórica

- Casos ERL → LEC: **81**
- Correlación de Spearman (score en ERL vs rendimiento en LEC): **0.46 [0.26, 0.62]**
- Atajo 1, KDA en ERL: 0.07 [-0.16, 0.29]
- Atajo 2, winrate del equipo en ERL: 0.07 [-0.15, 0.29]
- De los que estaban en la mitad alta del score, rindieron por encima de la mediana de LEC: **54%** (mitad baja: 20%)
- AUC del score para distinguir a quien ascendió del resto de ERL ese año: 0.73

![Validación](fig_validacion.png)

## Lista corta

| Jugador | Rol | Equipo | Liga | n | Score pct. |
|---|---|---|---|---|---|
| Looki | bot | Karmine Corp Blue | LFL | 38 | 100 |
| Deadly | bot | Skillcamp | LFL | 39 | 99 |
| Zicssi | jng | Solary | LFL | 55 | 100 |
| Thayger | jng | Galions | LFL | 71 | 99 |
| Sayn | mid | FN Esports | AL | 76 | 100 |
| Mercy9 | mid | Team Heretics Academy | LES | 58 | 99 |
| Piero | sup | Solary | LFL | 54 | 100 |
| Batuuu | sup | Team Heretics Academy | LES | 58 | 99 |
| Irrelevant | top | Berlin International Gaming | PRM | 81 | 100 |
| Kozi | top | UCAM Esports | LES | 62 | 99 |

![Ranking](fig_ranking.png)

![Estilos](fig_perfiles_estilo.png)

Ficha interactiva: [dashboard.html](dashboard.html) · Resumen de una página: [resumen_una_pagina.pdf](resumen_una_pagina.pdf) · Tablas para Power BI: [powerbi/](powerbi/)