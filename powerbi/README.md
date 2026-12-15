# Proyecto de Power BI

`Heretics.pbip` es un proyecto de Power BI en formato de texto (PBIP: modelo semántico en TMDL e informe en
PBIR). Se genera con `python scripts/build_powerbi.py`; no lo edites a mano si quieres poder regenerarlo.

## Abrirlo

1. Power BI Desktop (versión de 2025 o posterior). Si es la primera vez con PBIP: *Archivo → Opciones y
   configuración → Opciones → Características en versión preliminar* → activa **Formato de proyecto de Power BI
   (.pbip)** y **Formato de informe mejorado (PBIR)**, y reinicia.
2. *Archivo → Abrir* → `powerbi/Heretics.pbip`.
3. **Actualizar**. La primera vez Power BI pregunta por el acceso a la web: *Anónimo* y nivel de privacidad
   *Público* (son ficheros públicos de GitHub).

## De dónde lee los datos

De los CSV que publica el pipeline, por URL. El parámetro **UrlDatos** (*Transformar datos → Editar
parámetros*) tiene dos valores:

| Valor | Datos |
|---|---|
| `https://raw.githubusercontent.com/carlos-esplaa/Proyecto_esports/main/reports` (por defecto) | Reales, los del repositorio (Oracle's Elixir 2020–2026). Siempre disponibles. |
| `https://carlos-esplaa.github.io/Proyecto_esports` | Los de la web del portfolio: los mismos, o más recientes si el workflow semanal consigue descargar datos nuevos. |

Para trabajar con resultados locales, sube `reports/` (o `reports_demo/`) a cualquier servidor estático, o
cambia `LeerCsv` en *Transformar datos* por `File.Contents`.

## Páginas

| Página | Qué responde | Tablas |
|---|---|---|
| 1 · Scouting ERL | Ranking de candidatos; al seleccionar uno, su perfil por métrica (percentil frente a su rol en ERL) y los jugadores de LEC más parecidos | `Candidatos`, `CandidatoMetricas`, `Similares` |
| 2 · Informe de rival | Cada indicador del rival frente a la media de su liga | `RivalKPIs` |
| 3 · Draft | Efecto del nivel de quien elige cada campeón (sobrevalorados en naranja), meta actual y sinergias | `Campeones`, `Sinergias` |
| 4 · Probabilidad de victoria | Lo que vale una ventaja de oro según el minuto y los eventos que más cambian la probabilidad | `ValorOro`, `MomentosClave` (vacía hasta que haya timelines de ranked de la API de Riot) |

Relaciones: `CandidatoMetricas` y `Similares` → `Candidatos` por `ID jugador` (filtro de una dirección, desde
el ranking).

## Medidas principales

| Medida | Definición |
|---|---|
| `Percentil del jugador` | Percentil del score del jugador seleccionado (en blanco si hay varios) |
| `Percentil medio` | Media del percentil por métrica: con un jugador seleccionado, su perfil |
| `Valor del rival`, `Media de la liga`, `Diferencia con la liga` | Texto formateado según el tipo de indicador; los porcentajes se comparan en puntos porcentuales |
| `Efecto del nivel (pp)` | Winrate bruto suavizado − winrate ajustado por Elo, ×100, solo campeones con muestra suficiente |
| `Color efecto del nivel` | Naranja si es positivo (sobrevalorado), azul si es negativo; se usa en el gráfico y en la tabla |
| `Cambio de probabilidad (pp)` | Cambio medio de la probabilidad de victoria cuando ocurre cada evento, en toda la partida |
