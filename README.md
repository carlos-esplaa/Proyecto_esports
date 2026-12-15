# Portfolio de análisis de LoL competitivo

**Cuatro análisis sobre una misma base SQL de partidas profesionales que responden preguntas reales de un staff: a quién seguir en las ERL, qué hará el próximo rival, qué picks funcionan de verdad y en qué minuto se decide una partida. Cada uno se valida contra lo que pasó después (partidas no vistas, backtests semanales, saltos reales de ERL a LEC) y todo se regenera con un solo comando.**

![Probabilidad de victoria a lo largo de partidas de la liga](reports/winprob/fig_partidas.png)

> **Sobre las cifras.** Todo lo que ves en `reports/`, en la web y en el Power BI sale de los **datos reales de
> Oracle's Elixir**: 40.380 partidas profesionales de 33 ligas, de enero de 2020 a diciembre de 2026. Los CSV en
> bruto no se suben al repositorio (pesan unos 600 MB y son de Oracle's Elixir); para reproducirlo todo,
> [descárgalos](data/README.md) y ejecuta `python run_all.py`. Sin ellos, `python run_all.py --mode demo` corre los
> mismos proyectos con un dataset sintético del mismo esquema (es el que usan los tests) y escribe en `reports_demo/`.

## Qué sale

Ejecutado con Oracle's Elixir 2020–2026 (**40.380 partidas de 33 ligas, hasta el 06/12/2026**):

- **Scouting: el score anticipa quién rinde en LEC; el KDA y el winrate, no.** En los **81 jugadores que
  saltaron de una ERL a LEC**, el score en ERL tiene una correlación de **0,46 [0,26; 0,62]** con su
  rendimiento posterior en LEC, frente a **0,07** del KDA y **0,07** del winrate del equipo. De los que estaban
  en la mitad alta del score, el 54 % rindió por encima de la mediana de LEC; en la mitad baja, el 20 %.
  Lista corta 2026: Looki y Deadly (bot, LFL), Zicssi y Thayger (jungla, LFL), Sayn (mid, AL), Mercy9 (mid, LES),
  Piero (support, LFL), Batuuu (support, LES), Irrelevant (top, PRM) y Kozi (top, LES).
- **Probabilidad de victoria: con 2.000 de oro de ventaja al minuto 15 se gana el 75 % de las veces.** El
  modelo, evaluado en 5.976 partidas posteriores al entrenamiento, está bien calibrado (error de calibración
  0,02; AUC 0,83 al 15), y solo en el 34 % de las partidas el ganador ya está por encima del 80 % al minuto 15.
- **Draft: el nivel del equipo explica casi todo lo predecible.** Añadir los campeones al Elo apenas mejora la
  predicción en parches no vistos (log loss 0,6298 frente a 0,6305), y ninguna pareja de campeones supera el
  margen de ruido. Lo que sí aparece son picks que ganan más de lo que el nivel de quien los elige explica
  (Qiyana jungla, +10 pp con 141 partidas).
- **Informe de rival: describe bien al rival, pero no adivina su próxima partida.** En 182 semanas de LEC, el
  informe solo supera a la media de la liga en 2 de 5 predicciones (los bans que recibe, 22,2 % de aciertos
  frente a 21,7 %, y si va por delante al 15), y por márgenes mínimos. Sirve para preparar el plan de juego
  contra el estilo del rival; para anticipar su draft hay que cruzarlo con el meta de la semana.
- **Counters de línea: en profesional no se distinguen del ruido.** Quitando la fuerza general de cada campeón,
  los resultados de los enfrentamientos por línea no varían más de lo que explica el azar (806 cruces con 8 o
  más partidas en 25 parches). La herramienta en directo los encoge mucho y enseña el historial real. Su modelo de
  probabilidad (oro + kills + Elo previo, lo que se ve en la retransmisión) llega a un AUC de 0,861 en partidas
  posteriores, algo mejor que el del proyecto 4 (0,856) sin necesitar XP ni CS.

Los resultados completos están en `reports/` (cada carpeta tiene un `RESULTADOS.md` autogenerado).

**Web del portfolio:** [carlos-esplaa.github.io/Proyecto_esports](https://carlos-esplaa.github.io/Proyecto_esports). Es interactiva y está pensada
para quien no es analista: cada proyecto se explica en tres pasos (datos, método, comprobación), con un buscador
de jugadores y su ficha, la comparación de cualquier equipo de LEC con la liga, el mapa de campeones con
winrate aparente frente a corregido, una calculadora de probabilidad de victoria y un glosario.
Un workflow de GitHub Actions la regenera dos veces por semana con los datos de Oracle's Elixir más recientes
(si la descarga falla, publica los resultados reales guardados en `reports/`). **Power BI:** [powerbi/Heretics.pbip](powerbi/README.md),
con ficha de jugador, informe de rival, draft y probabilidad de victoria.

**Herramienta en directo:** [directo.html](https://carlos-esplaa.github.io/Proyecto_esports/directo.html), para usar
durante un partido o un scrim. En el draft sigue el orden profesional (con Fearless), sugiere bans y picks según
lo que suele jugar el rival y el meta, avisa de picks arriesgados de enseñar pronto y actualiza la probabilidad
de victoria con cada campeón. Durante la partida, con el reloj, el oro y las kills que se ven en la
retransmisión, da la probabilidad en cada momento y la dibuja con los objetivos anotados; se exporta a CSV o JSON
para el análisis posterior. Guarda el estado en el navegador por si se recarga la página.

## Los proyectos

| # | Proyecto | Pregunta del staff | Entregables | Detalle |
|---|---|---|---|---|
| 1 | **Scouting de ERL** | ¿Qué jugadores de ligas regionales europeas rinden como los que triunfan en LEC, y a cuáles seguir? | Ranking por rol, perfiles de estilo, validación con saltos reales a LEC, [ficha de jugador](reports/scouting/dashboard.html), [resumen de una página](reports/scouting/resumen_una_pagina.pdf), tablas para Power BI | [docs/1_scouting.md](docs/1_scouting.md) |
| 2 | **Informe de rival automatizado** | ¿Qué necesita saber un entrenador sobre el próximo rival en una página, y puede generarse solo cada semana? | [PDF por rival](reports/rival/informe_ejemplo.pdf), [dashboard](reports/rival/dashboard.html), backtest semana a semana, DAG de Airflow | [docs/2_informe_rival.md](docs/2_informe_rival.md) |
| 3 | **Análisis de draft** | ¿Qué picks y combinaciones funcionan de verdad, y cuáles parecen buenos solo porque los juegan los mejores equipos? | [Picks infravalorados y sobrevalorados](reports/draft/resumen_draft.md), sinergias, modelo de recomendación evaluado en parches no vistos, [dashboard](reports/draft/dashboard.html) | [docs/3_draft.md](docs/3_draft.md) |
| 4 | **Probabilidad de victoria en vivo** | ¿Cuánto vale una ventaja de oro, un dragón o una torre según el minuto, y cuándo se decide una partida? | Modelo calibrado de partidas profesionales, [qué minuto decide una partida](reports/winprob/que_minuto_decide.md), curvas de partidas | [docs/4_probabilidad_victoria.md](docs/4_probabilidad_victoria.md) |
| 5 | **Herramienta en directo** | ¿Qué banear y pickear ahora contra este rival, y cómo va la partida? | [Asistente de draft y probabilidad en vivo](https://carlos-esplaa.github.io/Proyecto_esports/directo.html), [modelos y counters](reports/directo/RESULTADOS.md) | [reports/directo/RESULTADOS.md](reports/directo/RESULTADOS.md) |
| 0 | **Base común** | Ingesta relanzable de Oracle's Elixir a un esquema en estrella, limpieza de nombres y Elo | [Esquema SQL](data/schema.sql), [cobertura](reports/base_comun/cobertura_ligas.csv) | [docs/0_base_comun.md](docs/0_base_comun.md) |

Los cuatro siguen los mismos criterios: parten de una pregunta que haría un entrenador o un analista,
incluyen una **validación** y una sección de **limitaciones**, terminan en una **recomendación** que el
staff podría aplicar y son **reproducibles** (dos ejecuciones desde cero producen ficheros idénticos byte a byte).

## Cómo ejecutarlo

Requisitos: Python 3.10 o superior y los CSV de Oracle's Elixir en `data/raw/oracles_elixir/`
([cómo conseguirlos](data/README.md); se intentan descargar solos si Google Drive lo permite).

```bash
git clone https://github.com/carlos-esplaa/Proyecto_esports.git
cd Proyecto_esports
python -m venv .venv
.venv\Scripts\activate            # Windows   (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
python run_all.py                 # carga los CSV reales en SQL y corre todos los proyectos
```

Los resultados quedan en `reports/<proyecto>/` (cada carpeta tiene un `RESULTADOS.md` autogenerado). En modo
demo se escriben en `reports_demo/`, que no se versiona, para no mezclarlos nunca con los reales.

| Comando | Qué hace |
|---|---|
| `python run_all.py --mode demo` | Todo con el dataset sintético, sin descargar nada (resultados en `reports_demo/`) |
| `python -m heretics rival --team "Nombre" --until 2026-07-01` | Informe de un rival con datos hasta una fecha (`pip install -e .` habilita también `heretics ...`) |
| `python -m heretics draft-recommend --side Blue --ally "top=Aatrox,jng=Vi" --enemy "mid=Ahri" --role mid` | Sugiere picks para un draft parcial |
| `python -m heretics riot-download --max-matches 500` | Descarga timelines de ranked con la API de Riot (necesita `RIOT_API_KEY` en `.env`) |
| `python -m heretics leaguepedia` | Completa la lista corta del scouting con fichas de Leaguepedia (país, edad, fichajes) |
| `python -m pytest -q` | Tests (incluida una ejecución completa con datos demo) |
| `python scripts/build_notebooks.py --execute` | Regenera y ejecuta los notebooks de exploración |
| `python -m heretics live` | Prepara los datos de la herramienta en directo (draft, counters, modelo de probabilidad) |
| `python -m heretics site` | Construye la web estática (`site/`) a partir de los resultados del modo activo |
| `python scripts/build_powerbi.py` | Regenera el proyecto de Power BI (`powerbi/Heretics.pbip`) |

Base de datos: SQLite por defecto (`data/heretics_real.db`; en modo demo, `data/heretics_demo.db`). Para PostgreSQL: `docker compose up -d` y
`DATABASE_URL=postgresql+psycopg://heretics:heretics@localhost:5432/heretics` en `.env`
(`pip install "psycopg[binary]"`). La automatización semanal está en [dags/heretics_weekly.py](dags/heretics_weekly.py)
(Airflow, o cron / Programador de tareas, explicado en el propio fichero); en la nube la hace
[.github/workflows/pages.yml](.github/workflows/pages.yml).

## Estructura

```
config/settings.yaml      ligas, temporadas, umbrales y pesos de cada proyecto (un único sitio)
data/                     guía de datos y licencias, esquema SQL, tablas de referencia (campeones, alias)
  raw/                    datos descargados o generados (no se suben al repositorio)
src/heretics/             código reutilizable
  data/                   descarga OE, generador demo, limpieza, ingesta, API de Riot, Leaguepedia
  common/                 Elo, estadística (Wilson, suavizado, bootstrap), gráficos, informes
  scouting/ rival/ draft/ winprob/   un módulo por proyecto (métricas, modelos, salidas)
  templates/              dashboards HTML y web del portfolio
  site.py                 web estática para GitHub Pages
notebooks/                exploración paso a paso (usa el mismo código que el pipeline)
reports/                  salidas con datos reales: figuras, PDFs, dashboards, CSV para Power BI, RESULTADOS.md
powerbi/                  proyecto de Power BI (PBIP), generado por scripts/build_powerbi.py
docs/                     una página por proyecto: pregunta, datos, método, validación, limitaciones
dags/                     DAG de Airflow para la actualización semanal (alternativa local al workflow)
tests/                    tests unitarios y de extremo a extremo
```

## Fuentes y licencias

- **Oracle's Elixir** (Tim Sevenhuysen, [oracleselixir.com](https://oracleselixir.com)): estadísticas de
  partidas profesionales. Fuente principal de los cuatro proyectos. Los CSV no se suben al repositorio.
- **Leaguepedia** ([lol.fandom.com](https://lol.fandom.com)): fichas y fichajes, contenido CC BY-SA 3.0.
- **API de Riot Games** ([developer.riotgames.com](https://developer.riotgames.com)): timelines de ranked.
  Este proyecto no está respaldado por Riot Games.

Detalle y condiciones de uso en [data/README.md](data/README.md).

---

*La primera versión de este repositorio (una app FastAPI + Streamlit de predicción LoL/Valorant) se conserva
en la rama `legacy/predictor-v1`.*
