# Draft — meta actual (parches 16.16–16.23)


## Picks infravalorados

Ganan más de lo que se espera por el nivel de quien los elige y no están entre los más presentes.

| Campeón | Rol | Picks | Presencia | WR bruto | WR ajustado | Elo medio de quien lo elige |
|---|---|---|---|---|---|---|
| Qiyana | Jungla | 141 | 25% | 60% | 60% | 1593 |
| Rakan | Soporte | 188 | 17% | 59% | 57% | 1593 |
| Kennen | Top | 26 | 3% | 65% | 57% | 1572 |
| LeBlanc | Mid | 63 | 13% | 59% | 57% | 1574 |
| Sejuani | Jungla | 62 | 6% | 60% | 57% | 1622 |

## Picks sobrevalorados

Buen winrate bruto que se explica sobre todo por el nivel de los equipos que los eligen.

| Campeón | Rol | Picks | Presencia | WR bruto | WR ajustado | Elo medio de quien lo elige |
|---|---|---|---|---|---|---|
| Shyvana | Jungla | 36 | 6% | 61% | 52% | 1604 |
| Lux | Soporte | 21 | 2% | 67% | 55% | 1622 |
| Ryze | Mid | 325 | 37% | 51% | 49% | 1589 |
| Ashe | ADC | 218 | 19% | 56% | 53% | 1602 |
| Olaf | Top | 224 | 45% | 50% | 48% | 1597 |

## Tres hallazgos accionables

1. **Priorizar Qiyana** (Jungla): gana +10.0 pp por encima de lo esperado por el nivel de quien lo juega (n=141) con solo un 25% de presencia. Con esa muestra es un candidato para probar en scrims, no una certeza.
2. **No copiar Shyvana por su winrate**: bruto 61% pero ajustado 52%; lo eligen equipos con Elo medio 1604.
3. **No forzar parejas**: la mejor (Corki + Rell, n=21) suma +13.3 pp sobre lo esperable por separado, dentro del margen de ruido (±21 pp con esa muestra); las parejas fuertes lo son por cada campeón, no por la combinación.

_Modelo:_ Añadir los campeones al Elo apenas cambia la predicción en parches no vistos (log loss 0.6298 vs 0.6305): el draft aporta como mucho una señal pequeña; el nivel del equipo explica casi todo lo predecible.

