# 0 · Base común: de Oracle's Elixir a SQL

**Pregunta.** ¿Cómo tener todas las partidas profesionales en una base consultable, limpia y que se actualice
sola, para que los cuatro análisis partan de los mismos datos?

## Datos

- **Oracle's Elixir**: un CSV por temporada con 12 filas por partida (10 jugadores + 2 equipos) y unas 165
  columnas: resultado, draft, oro/XP/CS a los 10-15-20-25, objetivos, daño, visión. Ligas usadas: LEC, las
  ERL europeas (LFL, LVP SL, PRM, NLC…), EMEA Masters y, para el draft, las grandes ligas de otras regiones.
- En modo demo, el generador (`src/heretics/data/synthetic.py`) escribe CSV con **exactamente el mismo
  esquema**, incluidas sus imperfecciones: jugadores sin `playerid`, cambios de nombre, rebrandings de equipos,
  mayúsculas y espacios inconsistentes.

## Esquema

Esquema en estrella con SQLAlchemy Core: el mismo código crea las tablas en SQLite, PostgreSQL o MySQL
(el DDL para PostgreSQL está en [data/schema.sql](../data/schema.sql);
`python -m heretics schema --dialect mysql` lo reescribe para otro motor).

| Tabla | Grano | Contenido |
|---|---|---|
| `fact_game` | partida | liga, fecha, parche, split, duración, si los datos están completos |
| `fact_team_game` | equipo × partida | resultado, lado, objetivos, oro/XP/CS en 10-15-20-25 |
| `fact_player_game` | jugador × partida | campeón, rol, KDA, daño, visión, diferencias con su rival de línea |
| `fact_draft` | equipo × partida | 5 picks por rol y orden, 5 bans |
| `dim_league`, `dim_patch`, `dim_team`, `dim_player`, `dim_champion` | | nivel de liga, parche normalizado («14.1» → «14.01»), nombre canónico, clase y etiquetas de campeón |
| `player_alias`, `team_alias` | | tabla de equivalencias de nombres |
| `feat_team_elo` | equipo × partida | Elo antes de cada partida |
| `ingest_log` | fichero | huella SHA-1 de cada CSV cargado |

## Método

1. **Ingesta relanzable.** `python -m heretics ingest` calcula la huella de cada CSV; si no ha cambiado no lo
   vuelve a cargar, y si ha cambiado borra e inserta sus partidas (idempotente). Así el mismo comando sirve
   para la carga inicial y para la actualización semanal ([dags/heretics_weekly.py](../dags/heretics_weekly.py)).
2. **Limpieza de nombres** (`src/heretics/data/cleaning.py`). Normaliza Unicode, espacios invisibles y
   mayúsculas, y asigna un identificador estable en cascada: equivalencia manual
   ([data/reference/player_aliases.csv](../data/reference/player_aliases.csv)) → mismo nombre, año y equipo →
   mismo nombre y año → mismo nombre. Lo que no se resuelve queda marcado como `unresolved:` y no entra en el
   scouting. El resumen va a [reports/base_comun/limpieza_nombres.json](../reports/base_comun/limpieza_nombres.json).
3. **Elo de equipos** (`src/heretics/common/elo.py`), calculado en orden cronológico con ventaja del lado azul
   y regresión a la media entre temporadas. Lo usan los cuatro proyectos para separar «qué hace un equipo» de
   «lo bueno que es».
4. **Fuerza de liga.** Con las partidas cruzadas de EMEA Masters se ajusta un modelo de Bradley-Terry que
   estima cuánto vale rendir en cada ERL respecto a la mejor.

## Validación

- Tests unitarios de normalización de parches y nombres, resolución de identificadores, lectura de CSV y Elo
  (`tests/test_units.py`).
- [reports/base_comun/cobertura_ligas.csv](../reports/base_comun/cobertura_ligas.csv): partidas por liga y
  año, porcentaje de jugadores sin resolver y de partidas sin datos a los 15.
- Probado con CSV reales de Oracle's Elixir: el de 2024 tenía 247 filas de jugador sin `playerid`; las 247 se
  resolvieron por nombre, año y equipo.

## Limitaciones

- Algunas ligas menores no tienen datos de los minutos 10-25 (`datacompleteness = partial`); los análisis que
  los necesitan las descartan y la cobertura lo deja a la vista.
- La limpieza de nombres no detecta a un jugador que cambia de nombre *y* de equipo a la vez: para eso está la
  tabla manual de equivalencias.
- Oracle's Elixir publica los CSV en Google Drive, que a veces bloquea la descarga automática por cuota; ver
  [data/README.md](../data/README.md).

## Cómo reproducir

```bash
python -m heretics ingest            # o --force para recargar todo
python -m heretics schema --dialect mysql     # DDL para otro motor
```
