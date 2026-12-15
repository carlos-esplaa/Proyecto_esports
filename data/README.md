# Datos: fuentes, licencias y cómo conseguirlos

Los datos en bruto **no se suben al repositorio** (`data/raw/` está en `.gitignore`). Se generan o se
descargan con los scripts de `src/heretics/data/`. Lo que sí se versiona:

| Ruta | Contenido |
|---|---|
| `schema.sql` | DDL del esquema en estrella (PostgreSQL; `python -m heretics schema --dialect mysql` para MySQL) |
| `reference/champion_tags.csv` | Rol habitual, clase y etiquetas de composición de cada campeón (elaboración propia) |
| `reference/player_aliases.csv`, `reference/team_aliases.csv` | Equivalencias manuales de nombres (`alias,id,note`) para casos que la limpieza automática no resuelve |

## Modo demo (datos sintéticos, para tests)

`python run_all.py --mode demo` genera en `data/raw/demo/` CSV con el esquema exacto de Oracle's Elixir y timelines de
ranked con el formato de la API de Riot, a partir de una semilla fija (42). Jugadores, equipos y resultados son
inventados; los campeones y las ligas son reales para que los análisis tengan sentido. El generador incluye a
propósito los problemas de los datos reales (nombres sucios, filas sin identificador, rebrandings) y «planta»
efectos conocidos (campeones sobrevalorados, jugadores que mejoran al subir) para comprobar que los análisis
los detectan.

## Oracle's Elixir (modo real, por defecto)

- Web: [oracleselixir.com](https://oracleselixir.com/tools/downloads). Autor: Tim Sevenhuysen.
- Un CSV por año, publicado en una carpeta pública de Google Drive (su identificador está en
  `config/settings.yaml`, `real_data.gdrive_folder_id`).
- Uso: datos gratuitos para análisis no comerciales citando la fuente. Este repositorio los cita en cada
  informe y no los redistribuye.

`python run_all.py` intenta descargarlos solo. Google Drive a veces responde «Quota exceeded» o
pide confirmación para ficheros grandes; en ese caso el programa se detiene con este aviso y basta con:

1. Abrir la carpeta de descargas desde la web de Oracle's Elixir.
2. Descargar los años configurados en `real_data.years` (por defecto 2024, 2025 y 2026).
3. Dejarlos, sin renombrar, en `data/raw/oracles_elixir/`
   (p. ej. `data/raw/oracles_elixir/2025_LoL_esports_match_data_from_OraclesElixir.csv`).
4. Volver a lanzar `python run_all.py`. La ingesta solo carga los ficheros nuevos o modificados.

Los resultados del modo real se escriben en `reports/` y se versionan (son tablas agregadas, figuras e informes, no
los CSV de Oracle's Elixir); los del modo demo, en `reports_demo/` (fuera de git). La temporada en curso se vuelve a
descargar si el CSV local tiene más de `real_data.refresh_days` días. En GitHub Actions
([pages.yml](../.github/workflows/pages.yml)) los CSV se guardan en la caché entre ejecuciones, y, si la descarga
falla, la web se construye con los resultados reales de `reports/`.

## API de Riot Games (versión 2 de probabilidad de victoria)

- Portal: [developer.riotgames.com](https://developer.riotgames.com). Hace falta una clave (la de desarrollo
  caduca cada 24 h; para uso continuado, una clave personal de proyecto).
- Copia `.env.example` a `.env` y rellena `RIOT_API_KEY`. La clave nunca se sube al repositorio.
- `python -m heretics riot-download --max-matches 2000` recorre la ladder de la región configurada
  (`winprob.riot` en `config/settings.yaml`), descarga timelines respetando los límites (20 peticiones/s,
  100 cada 2 min, y espera lo que indique `Retry-After`) y los guarda en `data/raw/riot/timelines/` para no
  repetir peticiones.
- Las partidas profesionales no están en `match-v5`: con la API solo hay ranked.

*Proyecto no respaldado por Riot Games; no refleja la opinión de Riot Games ni de nadie implicado oficialmente
en la producción o gestión de sus propiedades. Riot Games y todas las propiedades asociadas son marcas
comerciales o marcas registradas de Riot Games, Inc.*

## Leaguepedia (opcional, scouting)

- [lol.fandom.com](https://lol.fandom.com), consultado con su API Cargo (tablas `Players`, `PlayerRedirects`,
  `RosterChanges`).
- Licencia del contenido: **CC BY-SA 3.0**. Si se publican fichas derivadas, hay que citar Leaguepedia y
  compartirlas con la misma licencia.
- `python -m heretics leaguepedia` completa la lista corta del scouting con país, fecha de nacimiento y
  fichajes, y guarda la respuesta en `data/raw/leaguepedia/` (caché).

## Base de datos

SQLite en `data/heretics_<modo>.db` por defecto. Para PostgreSQL o MySQL, define `DATABASE_URL` en `.env`
(hay un `docker-compose.yml` con PostgreSQL 16 listo para usar).
