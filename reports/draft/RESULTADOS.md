# Resultados — Análisis de draft


*Generado automáticamente (modo `real`). Ventana: últimos 6 parches (16.16–16.23), 1429 partidas.*

Resumen para el staff: [resumen_draft.md](resumen_draft.md) · Dashboard: [dashboard.html](dashboard.html)

![Bruto vs ajustado](fig_bruto_vs_ajustado.png)

## Sinergias

| pair | champ_a | champ_b | n | winrate | adj_wr | synergy |
|---|---|---|---|---|---|---|
| bot-sup | Corki | Rell | 21 | 0.524 | 0.503 | 0.133 |
| bot-sup | Ziggs | Nautilus | 11 | 0.636 | 0.536 | 0.128 |
| top-jng | Gnar | Naafiri | 14 | 0.786 | 0.610 | 0.126 |
| jng-mid | Xin Zhao | Anivia | 9 | 0.667 | 0.563 | 0.122 |
| top-jng | K'Sante | Nocturne | 12 | 0.667 | 0.607 | 0.116 |
| jng-mid | Xin Zhao | Azir | 9 | 0.444 | 0.503 | 0.111 |
| jng-mid | Pantheon | Orianna | 14 | 0.714 | 0.620 | 0.110 |
| jng-mid | Jarvan IV | Syndra | 37 | 0.622 | 0.570 | 0.110 |
| jng-mid | Jarvan IV | Orianna | 28 | 0.679 | 0.594 | 0.108 |
| top-jng | Renekton | Xin Zhao | 10 | 0.600 | 0.533 | 0.097 |

![Sinergias](fig_sinergias.png)

## Arquetipos de composición

| archetype | n | winrate | adj_wr | share |
|---|---|---|---|---|
| Engage | 2212 | 0.504 | 0.506 | 0.774 |
| Pick-off | 334 | 0.524 | 0.507 | 0.117 |
| Early game | 110 | 0.427 | 0.447 | 0.038 |
| Poke | 108 | 0.444 | 0.458 | 0.038 |
| Escalado | 74 | 0.459 | 0.448 | 0.026 |
| Mixta | 12 | 0.583 | 0.506 | 0.004 |
| Split push | 7 | 0.571 | 0.529 | 0.002 |
| Proteger al carry | 1 | 0.000 | 0.491 | 0.000 |

## Modelo de recomendación (walk-forward)

| model | log_loss | brier | auc | partidas |
|---|---|---|---|---|
| Campeones + Elo + lado | 0.6298 | 0.2203 | 0.6876 | 2350 |
| Solo Elo + lado | 0.6305 | 0.2204 | 0.6895 | 2350 |
| Solo campeones + lado | 0.6836 | 0.2452 | 0.5617 | 2350 |
| Solo lado (referencia) | 0.6878 | 0.2473 | 0.5000 | 2350 |

Añadir los campeones al Elo apenas cambia la predicción en parches no vistos (log loss 0.6298 vs 0.6305): el draft aporta como mucho una señal pequeña; el nivel del equipo explica casi todo lo predecible.

![Modelo](fig_modelo.png)

### Ejemplo: última partida de LEC (G2 Esports vs Movistar KOI), ocultando el mid azul

Pick real: **LeBlanc**. Sugerencias del modelo:

| Campeón | P(victoria) | Δ pp | Presencia |
|---|---|---|---|
| Sylas | 0.719 | 1.407 | 0.150 |
| Tristana | 0.718 | 1.284 | 0.117 |
| Akali | 0.717 | 1.163 | 0.444 |
| LeBlanc | 0.716 | 1.137 | 0.130 |
| Yone | 0.712 | 0.711 | 0.115 |

Bans sugeridos contra Movistar KOI (efecto del campeón × lo que lo juegan):

| Campeón | % de sus picks | Efecto (logit) | Amenaza |
|---|---|---|---|
| Qiyana | 0.029 | 0.124 | 0.004 |
| Ahri | 0.038 | 0.076 | 0.003 |
| Rakan | 0.019 | 0.093 | 0.002 |
| Yunara | 0.019 | 0.093 | 0.002 |
| Seraphine | 0.029 | 0.060 | 0.002 |



## Limitaciones

- Muchos campeones y pocas partidas: se usan suavizado, intervalos y validación en parches posteriores.
- El ajuste por Elo reduce el sesgo de «lo juegan los buenos», pero no es causal: el Elo no recoge todo (cambios de plantilla, preparación específica, scrims).
- El meta cambia cada parche: el modelo se reentrena por ventanas y envejece rápido.
- Los arquetipos salen de etiquetas manuales por campeón (data/reference/champion_tags.csv).