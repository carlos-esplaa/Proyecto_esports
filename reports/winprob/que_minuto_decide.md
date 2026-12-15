# ¿Qué minuto decide una partida?

> ⚠️ **Datos sintéticos de demostración.** Estas cifras salen del generador del repositorio y sirven para comprobar que el pipeline funciona de principio a fin; no describen jugadores ni equipos reales. Para resultados reales: `python run_all.py --mode real`.

- Una ventaja de **2.000 de oro** vale un 86% de probabilidad de victoria a los 15 y un 80% a los 25 (competitivo, modelo solo con oro).
- En competitivo, a partir de qué instantánea el ganador ya no baja del 80%: 20% al 10, 42% al 15, 61% al 20, 76% al 25.
- En ranked, la partida queda «decidida» (el futuro ganador ya no baja del 80%) en el minuto **20** de mediana (cuartiles 15–26); el 2% de las partidas no se decide hasta el final.
- Los eventos que más mueven la probabilidad son **Teamfight ganada (≥3 kills, +2)** (+14.1 pp) y **Heraldo** (+6.7 pp).

**Lectura para el staff:** ninguna ventaja temprana es definitiva: a los 15 solo el 42% de las partidas tiene ya al ganador por encima del 80%. Teamfight ganada (≥3 kills, +2) y heraldo son los momentos que más cambian la probabilidad, así que preparar esas peleas (visión, prioridad de línea, tiempos de reaparición) es donde más se gana o se pierde una partida.

![Valor del oro](fig_valor_oro.png)