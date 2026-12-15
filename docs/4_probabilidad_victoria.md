# 4 · Probabilidad de victoria

**Pregunta.** ¿Cuánto vale una ventaja de oro, un dragón o un barón según el minuto, y en qué momento queda
decidida una partida?

**Recomendación que produce.** Una página para el staff, [¿qué minuto decide una partida?](../reports/winprob/que_minuto_decide.md),
con el valor de una ventaja según el minuto y los momentos que más cambian la probabilidad.

## Datos

- **Versión 1, competitivo**: instantáneas de Oracle's Elixir a los 10, 15, 20 y 25 minutos (oro, XP, CS,
  kills, torres, dragones, heraldos, larvas). No se usan las columnas de final de partida, que revelarían el
  resultado.
- **Versión 2, minuto a minuto**: timelines de partidas ranked de la API de Riot (`match-v5`), descargadas con
  `python -m heretics riot-download` respetando los límites de la API y guardadas en caché para no repetir
  peticiones. En modo demo se usan partidas simuladas con el mismo formato.

## Método

1. **Separación por fecha.** Entrenamiento con las partidas anteriores a una fecha de corte y evaluación con
   las posteriores; ninguna partida aparece en los dos lados (hay una comprobación en el código que falla si
   ocurre).
2. **Dos modelos**: una regresión logística con interacciones con el minuto (el oro vale distinto al 10 que al
   25) y un gradient boosting.
3. **Métricas por minuto**: Brier, log loss, AUC, acierto y error de calibración (ECE). La calibración importa
   más que el acierto: si el modelo dice 70%, ese equipo tiene que ganar el 70% de las veces.
4. **Momentos clave**: para cada evento (dragón, heraldo, torre, barón, teamfight…) el cambio medio de
   probabilidad entre el minuto anterior y el siguiente.
5. **Minuto de decisión**: el primer minuto a partir del cual el futuro ganador ya no baja del 80%.
6. **Transferencia ranked → competitivo**: un modelo entrenado con ranked y otro con pro, con las mismas
   variables, evaluados sobre las mismas partidas pro de test.

## Validación

Todas las cifras de [reports/winprob/RESULTADOS.md](../reports/winprob/RESULTADOS.md) son sobre partidas
posteriores a las de entrenamiento: tablas por minuto, diagrama de calibración y AUC por minuto. Con los datos
reales (17.925 partidas de entrenamiento, 5.976 posteriores de evaluación) la logística y el boosting quedan
prácticamente empatados (Brier 0,154 frente a 0,155; AUC 0,856 frente a 0,855), así que se usa la logística, que
además se puede explicar; su error de calibración es 0,012. La parte de ranked (momentos clave y transferencia
a pro) necesita timelines de la API de Riot y no está en los resultados publicados.

![Curvas de partidas](../reports/winprob/fig_partidas.png)

## Limitaciones

- Oracle's Elixir solo da 4 instantáneas por partida y no fecha los objetivos: el minuto a minuto necesita
  timelines, que la API de Riot solo da para ranked (las partidas profesionales no están en `match-v5`).
- El impacto de un evento incluye lo que pasa a la vez (la pelea que da el barón): no es un efecto causal
  aislado.
- El valor de un objetivo «con el resto igualado» no incluye el oro que da, que ya está en la variable de oro.
- Los modelos no saben nada de composiciones: dos equipos con el mismo oro a los 20 no tienen la misma
  probabilidad si uno escala mucho mejor.

## Cómo reproducir

```bash
python -m heretics winprob
# minuto a minuto con datos reales (RIOT_API_KEY en .env):
python -m heretics riot-download --max-matches 2000
python -m heretics --mode real winprob
```
