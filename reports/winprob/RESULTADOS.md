# Resultados — Probabilidad de victoria


*Generado automáticamente (modo `real`).*

## Versión 1: competitivo (instantáneas 10/15/20/25)

Train: 17925 partidas antes del 20/05/2025; test: 5976 partidas posteriores (separación por fecha, sin compartir partidas).

| model | minute | n | brier | log_loss | auc | accuracy | ece |
|---|---|---|---|---|---|---|---|
| Logística | 10 | 5976 | 0.189 | 0.556 | 0.783 | 0.702 | 0.018 |
| Logística | 15 | 5976 | 0.167 | 0.499 | 0.833 | 0.747 | 0.021 |
| Logística | 20 | 5943 | 0.141 | 0.431 | 0.880 | 0.796 | 0.025 |
| Logística | 25 | 5320 | 0.117 | 0.364 | 0.917 | 0.831 | 0.015 |
| Logística | todas | 23215 | 0.154 | 0.465 | 0.856 | 0.767 | 0.012 |
| Gradient boosting | 10 | 5976 | 0.189 | 0.557 | 0.782 | 0.704 | 0.021 |
| Gradient boosting | 15 | 5976 | 0.167 | 0.500 | 0.832 | 0.747 | 0.013 |
| Gradient boosting | 20 | 5943 | 0.142 | 0.432 | 0.880 | 0.794 | 0.022 |
| Gradient boosting | 25 | 5320 | 0.118 | 0.368 | 0.916 | 0.830 | 0.025 |
| Gradient boosting | todas | 23215 | 0.155 | 0.467 | 0.855 | 0.767 | 0.011 |

Modelo elegido para las gráficas: **Logística** (menor Brier).

![Calibración](fig_calibracion.png)

![AUC por minuto](fig_auc_por_minuto.png)

### Lo que vale una ventaja de oro

| minuto | ventaja_oro | p_victoria | sobre_igualdad_pp |
|---|---|---|---|
| 10 | 1000 | 0.700 | 18.429 |
| 10 | 2000 | 0.836 | 32.081 |
| 10 | 3000 | 0.918 | 40.260 |
| 10 | 5000 | 0.982 | 46.645 |
| 15 | 1000 | 0.637 | 13.266 |
| 15 | 2000 | 0.751 | 24.733 |
| 15 | 3000 | 0.839 | 33.494 |
| 15 | 5000 | 0.939 | 43.529 |
| 20 | 1000 | 0.610 | 11.515 |
| 20 | 2000 | 0.714 | 21.920 |
| 20 | 3000 | 0.800 | 30.460 |
| 20 | 5000 | 0.911 | 41.549 |
| 25 | 1000 | 0.596 | 10.838 |
| 25 | 2000 | 0.695 | 20.817 |
| 25 | 3000 | 0.780 | 29.246 |
| 25 | 5000 | 0.895 | 40.756 |

![Valor del oro](fig_valor_oro.png)

### Partidas de la liga

![Partidas](fig_partidas.png)

## Versión 2: minuto a minuto (ranked)

_No hay timelines descargadas. Pon RIOT_API_KEY en .env y lanza `python -m heretics riot-download`._

Análisis breve: [que_minuto_decide.md](que_minuto_decide.md)

## Limitaciones

- Las instantáneas de Oracle's Elixir solo dan 4 puntos por partida y sin objetivos fechados.
- Un modelo de ranked no se transfiere tal cual al competitivo (distinta forma de convertir ventajas).
- El impacto de un evento se mide en el minuto en que ocurre: incluye lo que pasa a la vez (p. ej. la pelea que da el barón). No es un efecto causal aislado.
- Precisión no basta: se reporta calibración (ECE y diagrama), porque el 70% tiene que ganar el 70%.