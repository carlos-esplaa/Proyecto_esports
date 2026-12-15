# Draft — meta actual (parches 16.13–16.18)

> ⚠️ **Datos sintéticos de demostración.** Estas cifras salen del generador del repositorio y sirven para comprobar que el pipeline funciona de principio a fin; no describen jugadores ni equipos reales. Para resultados reales: `python run_all.py --mode real`.

## Picks infravalorados

Ganan más de lo que se espera por el nivel de quien los elige y no están entre los más presentes.

| Campeón | Rol | Picks | Presencia | WR bruto | WR ajustado | Elo medio de quien lo elige |
|---|---|---|---|---|---|---|
| Vex | Mid | 17 | 21% | 76% | 63% | 1488 |
| Tahm Kench | Soporte | 12 | 7% | 83% | 61% | 1606 |
| Skarner | Top | 11 | 6% | 73% | 57% | 1580 |
| Ziggs | ADC | 30 | 21% | 63% | 57% | 1590 |
| Amumu | Jungla | 14 | 9% | 64% | 57% | 1503 |

## Picks sobrevalorados

Buen winrate bruto que se explica sobre todo por el nivel de los equipos que los eligen.

| Campeón | Rol | Picks | Presencia | WR bruto | WR ajustado | Elo medio de quien lo elige |
|---|---|---|---|---|---|---|
| Zilean | Soporte | 80 | 48% | 65% | 52% | 1643 |
| Kalista | ADC | 86 | 62% | 69% | 56% | 1627 |
| Zeri | ADC | 38 | 23% | 63% | 51% | 1634 |
| Malphite | Soporte | 64 | 35% | 66% | 54% | 1647 |
| Heimerdinger | Top | 41 | 35% | 66% | 54% | 1578 |

## Tres hallazgos accionables

1. **Priorizar Vex** (Mid): gana +13.4 pp por encima de lo esperado por el nivel de quien lo juega (n=17) con solo un 21% de presencia. Con esa muestra es un candidato para probar en scrims, no una certeza.
2. **No copiar Zilean por su winrate**: bruto 65% pero ajustado 52%; lo eligen equipos con Elo medio 1643.
3. **No forzar parejas**: la mejor (Kalista + Zilean, n=17) suma +2.0 pp sobre lo esperable por separado, dentro del margen de ruido (±24 pp con esa muestra); las parejas fuertes lo son por cada campeón, no por la combinación.

_Modelo:_ Añadir los campeones al Elo apenas cambia la predicción en parches no vistos (log loss 0.5890 vs 0.5883): el draft aporta como mucho una señal pequeña; el nivel del equipo explica casi todo lo predecible.

**Comprobación contra la verdad simulada (solo demo):** el generador «plantó» 8 campeones sobrevalorados y 8 infravalorados. De los 5 señalados como sobrevalorados, 3 son plantados; de los 5 infravalorados, 0 lo son. (No todos los plantados tienen partidas suficientes en la ventana actual.)