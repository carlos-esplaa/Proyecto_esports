# 2 · Informe de rival automatizado

**Pregunta.** ¿Qué necesita saber un entrenador del próximo rival en una página, y puede generarse solo cada
semana sin que un analista lo rehaga a mano?

**Recomendación que produce.** Un PDF de una página por rival ([ejemplo](../reports/rival/informe_ejemplo.pdf))
con draft, ritmo, objetivos y jugadores clave, y 3-5 frases accionables con el número de partidas detrás.

## Datos

Oracle's Elixir: las partidas del rival y de su liga. El informe se parametriza por equipo y fechas:

```bash
python -m heretics rival --team "Nombre del equipo" --since 2026-01-01 --until 2026-07-01
```

## Método

1. **Ventana de partidas.** Últimos 6 parches; si hay menos de 5 partidas se amplía hacia atrás y el informe
   lo avisa. Solo cuentan las partidas con al menos 4 de los 5 jugadores actuales, para no describir a una
   plantilla que ya no existe.
2. **Contexto.** Cada indicador se muestra junto a la media de la liga en el mismo periodo, y los resultados
   se comparan con lo esperado por el Elo (victorias por encima o por debajo de lo esperado).
3. **Bloques del informe**: draft (picks por rol, bans que hace y que recibe, prioridad de primera ronda),
   ritmo (oro a los 15, duración, cómo cierran ventajas y remontan), objetivos (primer dragón, heraldo, larvas,
   barón), jugadores clave (percentiles por línea frente a su liga).
4. **Frases automáticas.** Reglas sencillas que solo se disparan si la diferencia con la liga es grande y hay
   partidas suficientes, siempre con la n: «Primer dragón en el 72% de sus partidas (liga 50%, n=18)».
5. **Automatización.** [dags/heretics_weekly.py](../dags/heretics_weekly.py) carga los CSV nuevos cada lunes y
   regenera los informes de todos los rivales; el mismo fichero explica cómo hacerlo con cron o con el
   Programador de tareas de Windows si no hay Airflow.

## Validación

¿El informe acierta lo que el rival hace la semana siguiente mejor que suponer que juega como la media de la
liga? Para cada equipo y cada semana de la última temporada se genera el informe con los datos anteriores y se
compara con lo que pasó esa semana:

| Patrón | Medida |
|---|---|
| Picks | % de sus picks que estaban en el top-3 del rol según el informe |
| Bans | % de los bans recibidos que estaban en el top-5 «le banean» |
| Primer dragón, por delante a los 15 | Brier score de la tasa del informe frente al 50% |
| Duración | Error absoluto medio en minutos |

Resultados en [reports/rival/RESULTADOS.md](../reports/rival/RESULTADOS.md) y un caso concreto, informe
previo frente a lo que pasó, en [caso_real.md](../reports/rival/caso_real.md). Con los datos reales
(182 equipo-semanas de LEC) el informe solo mejora a la media de la liga en los bans que recibe el rival (22,2 %
de aciertos frente a 21,7 %) y en «por delante a los 15» (Brier 0,247 frente a 0,250), por márgenes mínimos; en
picks, primer dragón y duración **no** la mejora. El informe lo dice para que nadie se fíe de esas secciones más
de la cuenta: describe bien el estilo del rival, pero para anticipar su draft hay que cruzarlo con el meta.

## Limitaciones

- No hay scrims ni VOD: el informe describe lo que el rival hizo en oficial, no lo que está preparando.
- Con 2-3 partidas por semana y cambios de parche, los porcentajes tienen mucho ruido; por eso cada cifra
  lleva su n y la ventana se amplía si hace falta.
- Detectar la plantilla actual depende de que Oracle's Elixir tenga bien los nombres (ver la limpieza en la
  [base común](0_base_comun.md)).

## Cómo reproducir

```bash
python -m heretics rival                       # todos los rivales de LEC + backtest
python -m heretics rival --team "X" --no-backtest
```
