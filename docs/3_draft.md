# 3 · Análisis de draft

**Pregunta.** ¿Qué campeones y combinaciones funcionan de verdad en el parche actual, y cuáles parecen buenos
solo porque los eligen los mejores equipos?

**Recomendación que produce.** Una lista de picks infravalorados y sobrevalorados con tres hallazgos para el
staff ([resumen_draft.md](../reports/draft/resumen_draft.md)) y un recomendador de picks y bans para un draft
parcial.

## Datos

Oracle's Elixir: picks, bans y orden del draft de LEC y, si se activa en la configuración, de LCK, LPL, LTA y
otras ligas grandes (más partidas por parche). Ventana móvil de los últimos 6 parches.

## Método

1. **Presencia, pick, ban y winrate** por campeón y parche, con intervalos de Wilson para que un 80% con 5
   partidas no parezca lo mismo que un 55% con 60.
2. **Winrate ajustado por el nivel de quien lo elige.** Para cada partida se compara el resultado con lo que
   predecía el Elo de los dos equipos; el winrate ajustado es 0,5 + la suma de esas diferencias, suavizada
   hacia 0,5 con un prior de 20 partidas. Un campeón que solo juegan los dos mejores equipos tendrá winrate
   bruto alto y ajustado normal: ese es el «sobrevalorado».
3. **Sinergias**: lo que gana una pareja (top-jungla, mid-jungla, ADC-soporte) por encima de la suma de cada
   campeón por separado, con el mismo suavizado. Solo se recomienda practicar una pareja si su sinergia supera
   el margen de ruido de un winrate con esa muestra (±1,96·√(0,25/n): ±21 pp con 21 partidas); con los datos
   reales de 2026 ninguna lo supera.
4. **Arquetipos de composición** (engage, poke, pick-off, proteger al carry, split push, escalado, early) a
   partir de etiquetas manuales por campeón en
   [data/reference/champion_tags.csv](../data/reference/champion_tags.csv).
5. **Recomendador**: regresión logística con un indicador por campeón y lado y la diferencia de Elo. La
   regularización se elige con el último parche de entrenamiento y se evalúa **en parches que el modelo no ha
   visto** (walk-forward: entrena hasta el parche *p*, predice *p+1*).

## Validación

- Comparación del modelo con draft frente a uno que solo usa el Elo y el lado, en las mismas partidas de
  parches no vistos (log loss, Brier, AUC).
- En modo demo, el generador «planta» campeones sobrevalorados e infravalorados y se comprueba cuántos detecta.

Resultados en [reports/draft/RESULTADOS.md](../reports/draft/RESULTADOS.md). Con los datos reales
(Oracle's Elixir 2020–2026) añadir los campeones al Elo **apenas cambia** la predicción en parches no vistos
(log loss 0,6298 frente a 0,6305), y el pipeline lo escribe así en el resumen: el draft importa, pero con unas
decenas de partidas por campeón y parche su señal queda por debajo del ruido, y el análisis útil es el de
«ajustado frente a bruto», no la predicción. Tampoco se distinguen del ruido los counters de línea
([reports/directo/RESULTADOS.md](../reports/directo/RESULTADOS.md)).

## Entregables

| Fichero | Contenido |
|---|---|
| [resumen_draft.md](../reports/draft/resumen_draft.md) | Infravalorados, sobrevalorados y tres hallazgos |
| [dashboard.html](../reports/draft/dashboard.html) | Tabla por campeón filtrable, bruto frente a ajustado, sinergias |
| [campeones_meta_actual.csv](../reports/draft/campeones_meta_actual.csv), [sinergias.csv](../reports/draft/sinergias.csv), [arquetipos.csv](../reports/draft/arquetipos.csv) | Tablas completas |

Recomendación para un draft concreto:

```bash
python -m heretics draft-recommend --side Blue --ally "top=Aatrox,jng=Vi" --enemy "mid=Ahri,bot=Kalista" --bans "Zeri" --role mid
```

## Limitaciones

- Muchos campeones y pocas partidas por parche: los intervalos son anchos y los hallazgos son para probar en
  scrims, no para dar por buenos.
- El ajuste por Elo reduce el sesgo de «lo juegan los buenos», pero no es causal: el Elo no recoge cambios de
  plantilla ni preparación específica.
- Las etiquetas de arquetipo son manuales y discutibles.
- El meta cambia en cada parche: los resultados envejecen rápido y hay que regenerarlos (el DAG semanal lo hace).

## Cómo reproducir

```bash
python -m heretics draft
```
