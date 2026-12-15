# Resultados — Análisis de draft

> ⚠️ **Datos sintéticos de demostración.** Estas cifras salen del generador del repositorio y sirven para comprobar que el pipeline funciona de principio a fin; no describen jugadores ni equipos reales. Para resultados reales: `python run_all.py --mode real`.

*Generado automáticamente (modo `demo`). Ventana: últimos 6 parches (16.13–16.18), 248 partidas.*

Resumen para el staff: [resumen_draft.md](resumen_draft.md) · Dashboard: [dashboard.html](dashboard.html)

![Bruto vs ajustado](fig_bruto_vs_ajustado.png)

## Sinergias

| pair | champ_a | champ_b | n | winrate | adj_wr | synergy |
|---|---|---|---|---|---|---|
| bot-sup | Kalista | Zilean | 17 | 0.882 | 0.596 | 0.020 |
| bot-sup | Zeri | Zilean | 8 | 0.750 | 0.531 | 0.002 |
| bot-sup | Kalista | Malphite | 13 | 0.769 | 0.553 | -0.046 |
| top-jng | Trundle | Ivern | 8 | 0.750 | 0.538 | -0.107 |

![Sinergias](fig_sinergias.png)

## Arquetipos de composición

| archetype | n | winrate | adj_wr | share |
|---|---|---|---|---|
| Engage | 335 | 0.504 | 0.509 | 0.675 |
| Pick-off | 66 | 0.394 | 0.420 | 0.133 |
| Early game | 34 | 0.676 | 0.599 | 0.069 |
| Poke | 24 | 0.333 | 0.431 | 0.048 |
| Escalado | 18 | 0.500 | 0.482 | 0.036 |
| Split push | 13 | 0.692 | 0.541 | 0.026 |
| Proteger al carry | 4 | 1.000 | 0.581 | 0.008 |
| Mixta | 2 | 0.000 | 0.440 | 0.004 |

## Modelo de recomendación (walk-forward)

| model | log_loss | brier | auc | partidas |
|---|---|---|---|---|
| Solo Elo + lado | 0.5883 | 0.2035 | 0.7336 | 451 |
| Campeones + Elo + lado | 0.5890 | 0.2028 | 0.7381 | 451 |
| Solo campeones + lado | 0.6394 | 0.2232 | 0.6961 | 451 |
| Solo lado (referencia) | 0.6935 | 0.2502 | 0.5000 | 451 |

Añadir los campeones al Elo apenas cambia la predicción en parches no vistos (log loss 0.5890 vs 0.5883): el draft aporta como mucho una señal pequeña; el nivel del equipo explica casi todo lo predecible.

![Modelo](fig_modelo.png)

### Ejemplo: última partida de LEC (Atlas Phoenix vs Atlas Tide), ocultando el mid azul

Pick real: **Zilean**. Sugerencias del modelo:

| Campeón | P(victoria) | Δ pp | Presencia |
|---|---|---|---|
| Vex | 0.648 | 1.133 | 0.214 |
| Mel | 0.644 | 0.777 | 0.060 |
| Ziggs | 0.643 | 0.702 | 0.214 |
| Seraphine | 0.641 | 0.478 | 0.157 |
| Corki | 0.641 | 0.458 | 0.044 |

Bans sugeridos contra Atlas Tide (efecto del campeón × lo que lo juegan):

| Campeón | % de sus picks | Efecto (logit) | Amenaza |
|---|---|---|---|
| Kalista | 0.080 | 0.044 | 0.004 |
| Trundle | 0.060 | 0.053 | 0.003 |
| Malphite | 0.100 | 0.026 | 0.003 |
| Ziggs | 0.050 | 0.030 | 0.002 |
| Ivern | 0.020 | 0.042 | 0.001 |

**Comprobación contra la verdad simulada (solo demo):** el generador «plantó» 8 campeones sobrevalorados y 8 infravalorados. De los 5 señalados como sobrevalorados, 3 son plantados; de los 5 infravalorados, 0 lo son. (No todos los plantados tienen partidas suficientes en la ventana actual.)

## Limitaciones

- Muchos campeones y pocas partidas: se usan suavizado, intervalos y validación en parches posteriores.
- El ajuste por Elo reduce el sesgo de «lo juegan los buenos», pero no es causal: el Elo no recoge todo (cambios de plantilla, preparación específica, scrims).
- El meta cambia cada parche: el modelo se reentrena por ventanas y envejece rápido.
- Los arquetipos salen de etiquetas manuales por campeón (data/reference/champion_tags.csv).