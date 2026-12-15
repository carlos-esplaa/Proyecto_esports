# Resultados — Probabilidad de victoria

> ⚠️ **Datos sintéticos de demostración.** Estas cifras salen del generador del repositorio y sirven para comprobar que el pipeline funciona de principio a fin; no describen jugadores ni equipos reales. Para resultados reales: `python run_all.py --mode real`.

*Generado automáticamente (modo `demo`).*

## Versión 1: competitivo (instantáneas 10/15/20/25)

Train: 2577 partidas antes del 16/02/2026; test: 860 partidas posteriores (separación por fecha, sin compartir partidas).

| model | minute | n | brier | log_loss | auc | accuracy | ece |
|---|---|---|---|---|---|---|---|
| Logística | 10 | 860 | 0.176 | 0.528 | 0.823 | 0.743 | 0.057 |
| Logística | 15 | 860 | 0.148 | 0.459 | 0.870 | 0.788 | 0.046 |
| Logística | 20 | 858 | 0.105 | 0.335 | 0.932 | 0.850 | 0.023 |
| Logística | 25 | 738 | 0.078 | 0.252 | 0.961 | 0.885 | 0.023 |
| Logística | todas | 3316 | 0.128 | 0.399 | 0.902 | 0.814 | 0.031 |
| Gradient boosting | 10 | 860 | 0.175 | 0.525 | 0.823 | 0.748 | 0.061 |
| Gradient boosting | 15 | 860 | 0.148 | 0.459 | 0.868 | 0.788 | 0.040 |
| Gradient boosting | 20 | 858 | 0.105 | 0.336 | 0.932 | 0.846 | 0.025 |
| Gradient boosting | 25 | 738 | 0.080 | 0.262 | 0.960 | 0.885 | 0.022 |
| Gradient boosting | todas | 3316 | 0.129 | 0.401 | 0.901 | 0.814 | 0.030 |

Modelo elegido para las gráficas: **Logística** (menor Brier).

![Calibración](fig_calibracion.png)

![AUC por minuto](fig_auc_por_minuto.png)

### Lo que vale una ventaja de oro

| minuto | ventaja_oro | p_victoria | sobre_igualdad_pp |
|---|---|---|---|
| 10 | 1000 | 0.790 | 25.374 |
| 10 | 2000 | 0.924 | 38.825 |
| 10 | 3000 | 0.975 | 43.932 |
| 10 | 5000 | 0.998 | 46.147 |
| 15 | 1000 | 0.723 | 18.909 |
| 15 | 2000 | 0.856 | 32.205 |
| 15 | 3000 | 0.931 | 39.716 |
| 15 | 5000 | 0.986 | 45.174 |
| 20 | 1000 | 0.692 | 16.408 |
| 20 | 2000 | 0.819 | 29.067 |
| 20 | 3000 | 0.901 | 37.265 |
| 20 | 5000 | 0.973 | 44.528 |
| 25 | 1000 | 0.668 | 16.514 |
| 25 | 2000 | 0.800 | 29.731 |
| 25 | 3000 | 0.888 | 38.572 |
| 25 | 5000 | 0.969 | 46.667 |

![Valor del oro](fig_valor_oro.png)

### Partidas de la liga

![Partidas](fig_partidas.png)

## Versión 2: minuto a minuto (ranked)

Train: 4500 partidas; test: 1500 posteriores al 14/09/2026.

| model | minute | n | brier | log_loss | auc | accuracy | ece |
|---|---|---|---|---|---|---|---|
| Logística | 5 | 1500 | 0.228 | 0.648 | 0.669 | 0.611 | 0.027 |
| Logística | 10 | 1500 | 0.205 | 0.596 | 0.745 | 0.665 | 0.032 |
| Logística | 15 | 1500 | 0.172 | 0.515 | 0.824 | 0.740 | 0.029 |
| Logística | 20 | 1500 | 0.110 | 0.342 | 0.927 | 0.837 | 0.015 |
| Logística | 25 | 1074 | 0.083 | 0.267 | 0.956 | 0.881 | 0.015 |
| Logística | 30 | 471 | 0.092 | 0.287 | 0.948 | 0.860 | 0.028 |
| Logística | 35 | 131 | 0.099 | 0.314 | 0.937 | 0.870 | 0.069 |
| Logística | 40 | 22 | 0.157 | 0.462 | 0.872 | 0.773 | 0.219 |
| Logística | todas | 41481 | 0.166 | 0.487 | 0.832 | 0.733 | 0.007 |
| Gradient boosting | 5 | 1500 | 0.228 | 0.646 | 0.669 | 0.611 | 0.020 |
| Gradient boosting | 10 | 1500 | 0.206 | 0.598 | 0.741 | 0.662 | 0.031 |
| Gradient boosting | 15 | 1500 | 0.172 | 0.516 | 0.822 | 0.735 | 0.018 |
| Gradient boosting | 20 | 1500 | 0.110 | 0.342 | 0.926 | 0.842 | 0.017 |
| Gradient boosting | 25 | 1074 | 0.085 | 0.275 | 0.955 | 0.885 | 0.022 |
| Gradient boosting | 30 | 471 | 0.097 | 0.302 | 0.943 | 0.862 | 0.026 |
| Gradient boosting | 35 | 131 | 0.114 | 0.353 | 0.919 | 0.855 | 0.067 |
| Gradient boosting | 40 | 22 | 0.188 | 0.541 | 0.829 | 0.727 | 0.269 |
| Gradient boosting | todas | 41481 | 0.167 | 0.491 | 0.830 | 0.732 | 0.009 |

### Momentos clave

| evento | fase | n | delta_pp | mediana_pp |
|---|---|---|---|---|
| Dragón elemental | todas | 6000 | 2.91 | 1.78 |
| Dragón elemental | antes del 15 | 2955 | 2.29 | 2.17 |
| Dragón elemental | 15-25 | 2589 | 3.31 | 1.48 |
| Dragón elemental | después del 25 | 456 | 4.64 | 1.08 |
| Alma de dragón | todas | 611 | 2.09 | 0.62 |
| Alma de dragón | 15-25 | 306 | 0.24 | 0.20 |
| Alma de dragón | después del 25 | 305 | 3.95 | 1.27 |
| Heraldo | todas | 1169 | 6.74 | 5.16 |
| Heraldo | antes del 15 | 795 | 6.54 | 5.10 |
| Heraldo | 15-25 | 374 | 7.18 | 5.24 |
| Larvas (cada una) | todas | 1500 | 1.67 | 1.76 |
| Larvas (cada una) | antes del 15 | 1500 | 1.67 | 1.76 |
| Torre | todas | 9638 | 3.66 | 0.78 |
| Torre | antes del 15 | 726 | 4.52 | 3.60 |
| Torre | 15-25 | 5766 | 3.35 | 0.68 |
| Torre | después del 25 | 3146 | 4.02 | 0.62 |
| Inhibidor | todas | 1398 | 0.90 | 0.04 |
| Inhibidor | 15-25 | 687 | 0.44 | 0.03 |
| Inhibidor | después del 25 | 711 | 1.34 | 0.07 |
| Barón | todas | 1671 | 6.50 | 2.38 |
| Barón | 15-25 | 977 | 5.99 | 2.34 |
| Barón | después del 25 | 694 | 7.22 | 2.43 |
| Dragón ancestral | todas | 147 | 6.70 | 1.51 |
| Dragón ancestral | después del 25 | 147 | 6.70 | 1.51 |
| Teamfight ganada (≥3 kills, +2) | todas | 5942 | 14.13 | 10.97 |
| Teamfight ganada (≥3 kills, +2) | antes del 15 | 525 | 17.67 | 15.54 |
| Teamfight ganada (≥3 kills, +2) | 15-25 | 3881 | 14.17 | 11.70 |
| Teamfight ganada (≥3 kills, +2) | después del 25 | 1536 | 12.80 | 5.68 |

![Momentos](fig_momentos_clave.png)

### Valor de cada objetivo (puntos de probabilidad con el resto igualado, logística)

| objetivo | 10 | 15 | 20 | 25 | 30 |
|---|---|---|---|---|---|
| 1.000 de oro (+800 XP) | 14.6 | 13.3 | 11.9 | 10.5 | 9.1 |
| Barón activo | – | – | -5.0 | 0.5 | 5.9 |
| Dragón | -0.1 | 0.1 | 0.3 | 0.6 | 0.8 |
| Heraldo | – | 0.4 | 0.5 | 0.7 | 0.8 |
| Inhibidor | – | – | 0.3 | 1.5 | 2.7 |
| Kill | -0.1 | -0.0 | 0.0 | 0.1 | 0.2 |
| Larva | 0.9 | 1.1 | 1.3 | 1.5 | 1.7 |
| Torre | -0.4 | -0.0 | 0.3 | 0.6 | 1.0 |

Cada valor es lo que suma el objetivo *además* del oro y la experiencia que ya da (por eso una kill o un dragón valen poco por sí solos); un valor cercano a cero o negativo significa que no añade nada más allá de ese oro (el modelo hace variar cada efecto de forma lineal con el minuto, así que los extremos son aproximados). «–»: el objetivo casi nunca existe en ese minuto.

### ¿Se transfiere un modelo de ranked al competitivo?

| modelo | n | brier | log_loss | auc | ece |
|---|---|---|---|---|---|
| Entrenado con pro | 3316 | 0.129 | 0.402 | 0.901 | 0.030 |
| Entrenado con ranked | 3316 | 0.133 | 0.414 | 0.902 | 0.062 |

Mismas variables (oro, XP, kills, minuto) evaluadas en las partidas pro de test. Si el de ranked queda peor calibrado es porque en ranked las ventajas se convierten de otra forma (más caos, menos control de objetivos).

Análisis breve: [que_minuto_decide.md](que_minuto_decide.md)

## Limitaciones

- Las instantáneas de Oracle's Elixir solo dan 4 puntos por partida y sin objetivos fechados.
- Un modelo de ranked no se transfiere tal cual al competitivo (distinta forma de convertir ventajas).
- El impacto de un evento se mide en el minuto en que ocurre: incluye lo que pasa a la vez (p. ej. la pelea que da el barón). No es un efecto causal aislado.
- Precisión no basta: se reporta calibración (ECE y diagrama), porque el 70% tiene que ganar el 70%.