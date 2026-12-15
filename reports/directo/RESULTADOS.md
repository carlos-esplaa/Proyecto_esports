# Herramienta en directo: modelos

*Generado automáticamente (modo demo, datos sintéticos).*

## Draft

- Modelo del proyecto 3 entrenado con los parches 16.13–16.18 (248 partidas); regularización C = 0.01.
- Enfrentamientos por línea con los últimos 25 parches: resultado frente a lo esperado por Elo, sin la fuerza general de cada campeón y encogido con 150 partidas ficticias.

### ¿Existen los counters de línea en profesional?

Si los enfrentamientos tuvieran efecto propio, sus resultados variarían más de lo que explica el azar. La tabla compara las dos varianzas; la señal es la desviación típica del efecto real que queda (en pp).

| parches | medida | min_partidas | enfrentamientos | varianza_observada | varianza_por_azar | señal_sd_pp |
|---|---|---|---|---|---|---|
| 12 | resultado del cruce | 8 | 18 | 0.0218 | 0.0206 | 3.5074 |
| 12 | cruce sin la fuerza de cada campeón | 8 | 18 | 0.0175 | 0.0206 | 0.0000 |
| 25 | resultado del cruce | 8 | 132 | 0.0229 | 0.0199 | 5.5112 |
| 25 | resultado del cruce | 15 | 26 | 0.0149 | 0.0108 | 6.4308 |
| 25 | cruce sin la fuerza de cada campeón | 8 | 132 | 0.0196 | 0.0199 | 0.0000 |
| 25 | cruce sin la fuerza de cada campeón | 15 | 26 | 0.0111 | 0.0108 | 1.7689 |
| 50 | resultado del cruce | 8 | 465 | 0.0185 | 0.0187 | 0.0000 |
| 50 | resultado del cruce | 15 | 129 | 0.0138 | 0.0106 | 5.6907 |
| 50 | cruce sin la fuerza de cada campeón | 8 | 465 | 0.0157 | 0.0187 | 0.0000 |
| 50 | cruce sin la fuerza de cada campeón | 15 | 129 | 0.0101 | 0.0106 | 0.0000 |

Quitando la fuerza general de cada campeón, la variación entre enfrentamientos no supera a la del azar: con los datos profesionales disponibles **no se distinguen counters de línea del ruido**. Por eso la herramienta los encoge mucho y enseña el historial real (victorias-derrotas) para que el staff lo valore. Las sinergias de parejas se encogen igual (el proyecto 3 ya mostró que ninguna supera el margen de ruido).
- 170 campeones, 1936 enfrentamientos, 50 equipos.

## Probabilidad durante la partida

Solo usa lo que se ve en la retransmisión (oro y kills) más el Elo previo de los equipos. Separación por fecha: entrenamiento antes del 16/02/2026, evaluación después.

| modelo | n | brier | log_loss | auc | ece |
|---|---|---|---|---|---|
| Oro + kills + Elo (directo) | 3316 | 0.124 | 0.389 | 0.908 | 0.034 |
| Oro + kills | 3316 | 0.128 | 0.399 | 0.902 | 0.031 |
| Oro + XP + CS + kills (proyecto 4) | 3316 | 0.128 | 0.399 | 0.902 | 0.031 |

Por minuto:

| modelo | minuto | n | brier | log_loss | auc | accuracy | ece |
|---|---|---|---|---|---|---|---|
| Oro + kills + Elo (directo) | 10 | 860 | 0.168 | 0.508 | 0.838 | 0.751 | 0.062 |
| Oro + kills + Elo (directo) | 15 | 860 | 0.144 | 0.448 | 0.878 | 0.784 | 0.042 |
| Oro + kills + Elo (directo) | 20 | 858 | 0.102 | 0.330 | 0.935 | 0.865 | 0.032 |
| Oro + kills + Elo (directo) | 25 | 738 | 0.077 | 0.249 | 0.963 | 0.889 | 0.024 |
| Oro + kills + Elo (directo) | todas | 3316 | 0.124 | 0.389 | 0.908 | 0.820 | 0.034 |
| Oro + kills | 10 | 860 | 0.176 | 0.528 | 0.825 | 0.747 | 0.056 |
| Oro + kills | 15 | 860 | 0.147 | 0.458 | 0.870 | 0.788 | 0.040 |
| Oro + kills | 20 | 858 | 0.105 | 0.336 | 0.932 | 0.850 | 0.024 |
| Oro + kills | 25 | 738 | 0.078 | 0.253 | 0.961 | 0.881 | 0.029 |
| Oro + kills | todas | 3316 | 0.128 | 0.399 | 0.902 | 0.814 | 0.031 |
| Oro + XP + CS + kills (proyecto 4) | 10 | 860 | 0.176 | 0.528 | 0.823 | 0.743 | 0.057 |
| Oro + XP + CS + kills (proyecto 4) | 15 | 860 | 0.148 | 0.459 | 0.870 | 0.788 | 0.046 |
| Oro + XP + CS + kills (proyecto 4) | 20 | 858 | 0.105 | 0.335 | 0.932 | 0.850 | 0.023 |
| Oro + XP + CS + kills (proyecto 4) | 25 | 738 | 0.078 | 0.252 | 0.961 | 0.885 | 0.023 |
| Oro + XP + CS + kills (proyecto 4) | todas | 3316 | 0.128 | 0.399 | 0.902 | 0.814 | 0.031 |

## Limitaciones

- Oracle's Elixir solo da instantáneas a los 10, 15, 20 y 25 minutos: fuera de ese rango el modelo extrapola.
- Dragones, barón y torres no entran en el modelo (no hay datos fechados de partidas profesionales); su efecto llega a través del oro.
- El Elo de equipos de ligas distintas solo se conecta por los torneos internacionales y EMEA Masters.
