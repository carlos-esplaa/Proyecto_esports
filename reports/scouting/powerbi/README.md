# Ficha de jugador en Power BI

> El informe ya está montado en [powerbi/Heretics.pbip](../../../powerbi/README.md). Esta guía explica las
> tablas por si quieres construir tu propia versión.

Estas tablas se regeneran con `python -m heretics scouting`. Para montar el dashboard:
*Obtener datos → Texto/CSV* con cada fichero (o *Carpeta* apuntando a esta carpeta).

## Tablas

| Fichero | Grano | Uso |
|---|---|---|
| `ranking_candidates.csv` | jugador de ERL (temporada actual) | Ranking: score, percentil, estilo, `shortlist`, percentil de cada métrica (`pct_*`) |
| `player_season.csv` | jugador × temporada (LEC y ERL) | Histórico de score, winrate, fiabilidad y estilo |
| `player_season_metrics.csv` | jugador × temporada × métrica | Formato largo para el radar y las barras de la ficha (`value` en bruto, `z` normalizado, `level` = top para LEC, erl para ERL) |
| `similar_lec_players.csv` | candidato × referente de LEC | Los 3 jugadores de LEC más parecidos y su similitud |
| `validation_cases.csv` | salto ERL → LEC | Página de validación: score en ERL frente a rendimiento en LEC |

## Relaciones

```
ranking_candidates[playerid] 1 ── * player_season[playerid]
ranking_candidates[playerid] 1 ── * player_season_metrics[playerid]
ranking_candidates[playerid] 1 ── * similar_lec_players[playerid]
```

Todas con dirección de filtro única, desde `ranking_candidates`.

## Medidas DAX

```dax
Partidas = SUM ( ranking_candidates[games] )

Score percentil = AVERAGE ( ranking_candidates[score_pct] )

Fiabilidad =
SELECTEDVALUE ( ranking_candidates[reliability], "varias" )

Valor métrica =
AVERAGE ( player_season_metrics[value] )

Mediana LEC métrica =
-- mediana de los jugadores de LEC del mismo rol, temporada y métrica que el jugador seleccionado
VAR m = SELECTEDVALUE ( player_season_metrics[metric] )
VAR y = SELECTEDVALUE ( player_season_metrics[year] )
VAR r = SELECTEDVALUE ( player_season_metrics[position] )
RETURN
    CALCULATE (
        MEDIAN ( player_season_metrics[value] ),
        REMOVEFILTERS ( ranking_candidates ),
        REMOVEFILTERS ( player_season_metrics ),
        player_season_metrics[level] = "top",
        player_season_metrics[metric] = m,
        player_season_metrics[year] = y,
        player_season_metrics[position] = r
    )

Similitud principal =
CALCULATE ( MAX ( similar_lec_players[similarity] ), similar_lec_players[rank] = 1 )
```

## Página «Ficha de jugador»

1. Segmentaciones arriba en una fila: rol (`position`), liga, partidas mínimas, solo lista corta.
2. Tabla de ranking: `playername`, `teamname`, `league`, `games`, `score_pct`, `reliability`, `style`.
3. Al seleccionar un jugador: tarjetas con partidas, percentil y fiabilidad; barras horizontales con
   `pct_*` por métrica (0-100, la línea del 50 es la mediana de su rol en ERL); tabla de similares de LEC.
4. Página de validación: dispersión `pre_pct` (eje X) frente a `lec_pct` (eje Y) de `validation_cases.csv`,
   con el texto de la correlación de [RESULTADOS.md](../RESULTADOS.md).

La misma ficha está ya montada en HTML, sin necesidad de Power BI: [dashboard.html](../dashboard.html).
