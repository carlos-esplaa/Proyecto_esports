# Resultados — Scouting de ERL

> ⚠️ **Datos sintéticos de demostración.** Estas cifras salen del generador del repositorio y sirven para comprobar que el pipeline funciona de principio a fin; no describen jugadores ni equipos reales. Para resultados reales: `python run_all.py --mode real`.

*Generado automáticamente por `python run_all.py` (modo `demo`).*

## Cobertura

- Temporada analizada: **2026**; candidatos de ERL con ≥ 15 partidas: **200** (fiabilidad alta: 200, media: 0).
- Referentes de LEC con muestra suficiente: **50**.

## Ajuste por nivel de liga (cruces en EMEA Masters)

| Liga | Fuerza (logit) | Partidas cruzadas | Coeficiente |
|---|---|---|---|
| LFL | -0.17 | 72 | 0.92 |
| LVP SL | -0.47 | 72 | 0.77 |
| NLC | -0.73 | 72 | 0.65 |
| PRM | 0.00 | 72 | 1.00 |

## Validación histórica

- Casos ERL → LEC: **24**
- Correlación de Spearman (score en ERL vs rendimiento en LEC): **0.42 [0.01, 0.78]**
- Atajo 1, KDA en ERL: 0.31 [-0.14, 0.67]
- Atajo 2, winrate del equipo en ERL: 0.48 [0.10, 0.78]
- De los que estaban en la mitad alta del score, rindieron por encima de la mediana de LEC: **75%** (mitad baja: 17%)
- AUC del score para distinguir a quien ascendió del resto de ERL ese año: 0.66

![Validación](fig_validacion.png)

## Lista corta

| Jugador | Rol | Equipo | Liga | n | Score pct. |
|---|---|---|---|---|---|
| Zortor | bot | Scarlet Sharks | PRM | 36 | 100 |
| Fivin | bot | Silver Rams | LVP SL | 39 | 98 |
| Tavkelbo | jng | Solar Rams | LFL | 50 | 100 |
| Zorzorbo | jng | Obsidian Ravens | PRM | 41 | 98 |
| Renqu | mid | Thunder Wolves | NLC | 39 | 100 |
| Nirvin | mid | Silver Lynx | LVP SL | 41 | 98 |
| Kelquvex | sup | Frost Hornets Academy | LFL | 38 | 100 |
| Renteltor | sup | Obsidian Ravens | PRM | 41 | 98 |
| Pekash | top | Frost Panthers | LFL | 38 | 100 |
| Zennir | top | Ember Ravens | LFL | 43 | 98 |

![Ranking](fig_ranking.png)

![Estilos](fig_perfiles_estilo.png)

Ficha interactiva: [dashboard.html](dashboard.html) · Resumen de una página: [resumen_una_pagina.pdf](resumen_una_pagina.pdf) · Tablas para Power BI: [powerbi/](powerbi/)