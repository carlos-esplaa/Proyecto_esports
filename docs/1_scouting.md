# 1 · Scouting de ERL y Challengers

**Pregunta.** ¿Qué jugadores de las ligas regionales europeas rinden como los que luego funcionan en LEC, y a
cuáles merece la pena seguir?

**Recomendación que produce.** Una lista corta de 10 jugadores (2 por rol) con su ficha, su estilo y los
jugadores de LEC a los que más se parecen, en un [resumen de una página](../reports/scouting/resumen_una_pagina.pdf).

## Datos

- Oracle's Elixir: partidas de LEC, ERL y EMEA Masters de las últimas temporadas.
- Leaguepedia (opcional, `python -m heretics leaguepedia`): país, fecha de nacimiento e historial de fichajes de
  la lista corta, para filtrar por edad o situación contractual.

## Método

1. **Métricas por rol** (`src/heretics/scouting/metrics.py`): diferencias de oro, XP y CS a los 15 con el rival
   de línea, daño por minuto y porcentaje del equipo, participación en kills, visión, muertes. Cada rol usa las
   suyas con pesos que se definen en [config/settings.yaml](../config/settings.yaml) (un soporte no se mide por
   daño).
2. **Normalización.** Cada métrica se centra por liga, parche y rol (o por split si el grupo tiene menos de 30
   partidas) y se estandariza por liga y temporada. Así un 60% de participación en kills en un parche de
   muchas peleas no se compara con uno de pocas.
3. **Muestras pequeñas.** Mínimo 15 partidas para entrar; además, el score se encoge hacia la media con un
   factor n/(n+10): con 15 partidas un jugador conserva el 60% de su diferencia, con 40 el 80%.
4. **Ajuste por liga.** El score se multiplica por el coeficiente de su liga, estimado con los cruces de EMEA
   Masters (ver [base común](0_base_comun.md)).
5. **Estilo.** K-means (2 o 3 grupos por rol, elegido por silueta) sobre variables de estilo, no de calidad:
   reparto de oro y daño, daño recibido, visión, presencia temprana. Cada grupo recibe una etiqueta legible
   («carry de daño · presente en todo el mapa»). Para cada candidato se buscan los 3 jugadores de LEC más
   parecidos (similitud coseno).

## Validación

La pregunta es si el score habría acertado en el pasado. Se toman todos los jugadores que dieron el salto de
una ERL a LEC (temporada *t* en ERL con ≥15 partidas, temporada *t+1* en LEC) y se compara su score en ERL con
su rendimiento en LEC:

- Correlación de Spearman con intervalo bootstrap al 95%.
- Frente a dos atajos que usaría cualquiera: el KDA y el winrate de su equipo en ERL.
- Tasa de acierto: de los que estaban en la mitad alta del score, ¿cuántos rindieron por encima de la mediana
  en LEC?

Resultados de la última ejecución, tabla de casos y figura en
[reports/scouting/RESULTADOS.md](../reports/scouting/RESULTADOS.md). Con los datos de demostración: 24 casos,
ρ = 0,42 [0,01; 0,78], por encima del KDA (0,31) y similar al winrate del equipo (0,48), con intervalos que se
solapan. Por eso el resumen presenta la lista como **indicativa**, no como una predicción.

**Con los datos reales (Oracle's Elixir 2020–2026):** 81 saltos ERL → LEC, ρ = **0,46 [0,26; 0,62]**, frente
a 0,07 del KDA y 0,07 del winrate del equipo, cuyos intervalos incluyen el cero. De la mitad alta del score,
el 54 % rindió por encima de la mediana de LEC (mitad baja: 20 %); AUC 0,73 para distinguir a quien ascendió.
Cada temporada de un jugador se separa por nivel: las partidas de LEC y las de ERL de un mismo año no se
mezclan, y la liga y el equipo salen de sus partidas domésticas (no de EMEA Masters).

## Entregables

| Fichero | Para quién |
|---|---|
| [resumen_una_pagina.pdf](../reports/scouting/resumen_una_pagina.pdf) | Staff: 10 jugadores, por qué y con qué fiabilidad |
| [dashboard.html](../reports/scouting/dashboard.html) | Analista: filtros por rol, liga y partidas mínimas; ficha con radar y comparación con la mediana de LEC |
| [powerbi/](../reports/scouting/powerbi/) | Tablas para montar la ficha de jugador en Power BI ([guía](../reports/scouting/powerbi/README.md)) |
| [ranking_erl.csv](../reports/scouting/ranking_erl.csv) | Ranking completo con percentiles por métrica |

## Limitaciones

- **Pocos casos de validación**: unos 20-30 saltos ERL → LEC por cada dos temporadas, así que el intervalo de
  la correlación es ancho. La lista sirve para decidir a quién ver jugar, no para fichar sin ver VOD.
- El ajuste por liga depende de las partidas de EMEA Masters, que son pocas y de los mejores equipos de cada
  liga.
- Las estadísticas no ven comunicación, actitud ni pool de campeones fuera de lo que se jugó en oficial.
- Un jugador que cambia de nombre y de equipo a la vez puede aparecer como dos (ver tabla de equivalencias).

## Cómo reproducir

```bash
python -m heretics scouting
python -m heretics leaguepedia     # opcional: fichas de la lista corta
```
