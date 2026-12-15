# Herramienta en directo: modelos

*Generado automáticamente.*

## Draft

- Modelo del proyecto 3 entrenado con los parches 16.16–16.23 (1429 partidas); regularización C = 0.01.
- Enfrentamientos por línea con los últimos 25 parches: resultado frente a lo esperado por Elo, sin la fuerza general de cada campeón y encogido con 150 partidas ficticias.

### ¿Existen los counters de línea en profesional?

Si los enfrentamientos tuvieran efecto propio, sus resultados variarían más de lo que explica el azar. La tabla compara las dos varianzas; la señal es la desviación típica del efecto real que queda (en pp).

| parches | medida | min_partidas | enfrentamientos | varianza_observada | varianza_por_azar | señal_sd_pp |
|---|---|---|---|---|---|---|
| 12 | resultado del cruce | 8 | 514 | 0.0144 | 0.0129 | 3.9555 |
| 12 | resultado del cruce | 15 | 323 | 0.0096 | 0.0077 | 4.3469 |
| 12 | cruce sin la fuerza de cada campeón | 8 | 514 | 0.0116 | 0.0129 | 0.0000 |
| 12 | cruce sin la fuerza de cada campeón | 15 | 323 | 0.0076 | 0.0077 | 0.0000 |
| 25 | resultado del cruce | 8 | 806 | 0.0132 | 0.0116 | 3.9650 |
| 25 | resultado del cruce | 15 | 557 | 0.0081 | 0.0069 | 3.4060 |
| 25 | cruce sin la fuerza de cada campeón | 8 | 806 | 0.0112 | 0.0116 | 0.0000 |
| 25 | cruce sin la fuerza de cada campeón | 15 | 557 | 0.0066 | 0.0069 | 0.0000 |
| 50 | resultado del cruce | 8 | 1254 | 0.0117 | 0.0105 | 3.4044 |
| 50 | resultado del cruce | 15 | 905 | 0.0075 | 0.0062 | 3.6876 |
| 50 | cruce sin la fuerza de cada campeón | 8 | 1254 | 0.0102 | 0.0105 | 0.0000 |
| 50 | cruce sin la fuerza de cada campeón | 15 | 905 | 0.0064 | 0.0062 | 1.6339 |

Quitando la fuerza general de cada campeón, la variación entre enfrentamientos no supera a la del azar: con los datos profesionales disponibles **no se distinguen counters de línea del ruido**. Por eso la herramienta los encoge mucho y enseña el historial real (victorias-derrotas) para que el staff lo valore. Las sinergias de parejas se encogen igual (el proyecto 3 ya mostró que ninguna supera el margen de ruido).
- 163 campeones, 2826 enfrentamientos, 209 equipos.

## Probabilidad durante la partida

Solo usa lo que se ve en la retransmisión (oro y kills) más el Elo previo de los equipos. Separación por fecha: entrenamiento antes del 20/05/2025, evaluación después.

| modelo | n | brier | log_loss | auc | ece |
|---|---|---|---|---|---|
| Oro + kills + Elo (directo) | 23215 | 0.152 | 0.459 | 0.861 | 0.009 |
| Oro + kills | 23215 | 0.158 | 0.475 | 0.849 | 0.012 |
| Oro + XP + CS + kills (proyecto 4) | 23215 | 0.154 | 0.465 | 0.856 | 0.012 |

Por minuto:

| modelo | minuto | n | brier | log_loss | auc | accuracy | ece |
|---|---|---|---|---|---|---|---|
| Oro + kills + Elo (directo) | 10 | 5976 | 0.183 | 0.540 | 0.797 | 0.723 | 0.016 |
| Oro + kills + Elo (directo) | 15 | 5976 | 0.162 | 0.487 | 0.842 | 0.755 | 0.012 |
| Oro + kills + Elo (directo) | 20 | 5943 | 0.140 | 0.427 | 0.883 | 0.795 | 0.019 |
| Oro + kills + Elo (directo) | 25 | 5320 | 0.119 | 0.370 | 0.914 | 0.828 | 0.015 |
| Oro + kills + Elo (directo) | todas | 23215 | 0.152 | 0.459 | 0.861 | 0.774 | 0.009 |
| Oro + kills | 10 | 5976 | 0.195 | 0.569 | 0.770 | 0.690 | 0.027 |
| Oro + kills | 15 | 5976 | 0.169 | 0.506 | 0.827 | 0.742 | 0.016 |
| Oro + kills | 20 | 5943 | 0.144 | 0.438 | 0.876 | 0.790 | 0.022 |
| Oro + kills | 25 | 5320 | 0.121 | 0.376 | 0.911 | 0.827 | 0.014 |
| Oro + kills | todas | 23215 | 0.158 | 0.475 | 0.849 | 0.760 | 0.012 |
| Oro + XP + CS + kills (proyecto 4) | 10 | 5976 | 0.189 | 0.556 | 0.783 | 0.702 | 0.018 |
| Oro + XP + CS + kills (proyecto 4) | 15 | 5976 | 0.167 | 0.499 | 0.833 | 0.747 | 0.021 |
| Oro + XP + CS + kills (proyecto 4) | 20 | 5943 | 0.141 | 0.431 | 0.880 | 0.796 | 0.025 |
| Oro + XP + CS + kills (proyecto 4) | 25 | 5320 | 0.117 | 0.364 | 0.917 | 0.831 | 0.015 |
| Oro + XP + CS + kills (proyecto 4) | todas | 23215 | 0.154 | 0.465 | 0.856 | 0.767 | 0.012 |

## Limitaciones

- Oracle's Elixir solo da instantáneas a los 10, 15, 20 y 25 minutos: fuera de ese rango el modelo extrapola.
- Dragones, barón y torres no entran en el modelo (no hay datos fechados de partidas profesionales); su efecto llega a través del oro.
- El Elo de equipos de ligas distintas solo se conecta por los torneos internacionales y EMEA Masters.
