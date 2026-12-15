# Resultados — Informe de rival automatizado

> ⚠️ **Datos sintéticos de demostración.** Estas cifras salen del generador del repositorio y sirven para comprobar que el pipeline funciona de principio a fin; no describen jugadores ni equipos reales. Para resultados reales: `python run_all.py --mode real`.

*Generado automáticamente (modo `demo`).*

- Informes generados: **10** rivales de LEC ([carpeta](informes/)); ejemplo: [Atlas Phoenix](informe_ejemplo.pdf); dashboard: [dashboard.html](dashboard.html).
- Backtest: **221** combinaciones equipo-semana de la última temporada.

## Backtest frente a la media de la liga

| patrón | informe | referencia_liga | mejor_es | equipo-semanas | % semanas en que el informe gana |
|---|---|---|---|---|---|
| Picks de la semana en el top-3 por rol | 0.261 | 0.201 | más alto | 221 | 0.493 |
| Bans recibidos en el top-5 'le banean' | 0.131 | 0.139 | más alto | 221 | 0.222 |
| Brier primer dragón | 0.237 | 0.250 | más bajo | 221 | 0.570 |
| Brier 'por delante a los 15' | 0.214 | 0.250 | más bajo | 221 | 0.656 |
| Error en duración (min) | 2.596 | 2.576 | más bajo | 221 | 0.489 |

![Backtest](fig_backtest.png)

## Caso real

Informe de **Atlas Phoenix** generado antes de la semana 2026-07-13/2026-07-19 (3 partidas): ver [caso_real.md](caso_real.md).