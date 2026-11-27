# Demo Paper de diez minutos

## Preparación

Ejecuta `./Iniciar-Paper.command`. Abre `http://127.0.0.1:18767/`, ingresa la clave local que imprime el lanzador y confirma que **Mercado** muestra velas y cotizaciones de BTC/USDT. Ten a la mano el repositorio y la presentación. Ollama es opcional para esta demo.

La pantalla de **Demo Paper** muestra arriba datos en vivo de MEXC. Los ciclos presentados debajo reproducen **velas históricas** con órdenes virtuales. La reproducción automática avanza aproximadamente cada 25 segundos. El entrenamiento y la toma de decisiones en la corrida prospectiva diaria son actividades independientes.

| Minuto | Evidencia que se muestra |
|---|---|
| 0–1 | Abrir Demo Paper e iniciar el replay. Mostrar cotización y hora de consulta de MEXC. |
| 1–3 | Explicar fecha UTC, pronóstico congelado y umbral. Describir tamaño por riesgo y costos por lado. |
| 3–5 | Mostrar el caso del 1 de marzo de 2025. Entrada 83,908.22 USDT, 0.089705 BTC, SL 78,518.49, TP 94,687.70 y RR neto 1.93. |
| 5–7 | Mostrar el ciclo siguiente. El TP produjo una salida virtual de 94,630.88 USDT y **+953.87 USDT** de PnL neto. La hora muestra la vela que activó el nivel. |
| 7–9 | Revisar operaciones, costos y el hash del ciclo. Exportar JSON para reconstruir la evidencia. |
| 9–10 | Mostrar el PnL acumulado de **+738.22 USDT** del ensayo, el límite de la muestra y el resultado reservado negativo. |

**Ver caso trazado** coloca el panel en la compra del 1 de marzo para ensayar sin esperar. **Siguiente ciclo** muestra la salida. Para una pasada continua, inicia la reproducción desde el comienzo y usa el tiempo entre ciclos para explicar los puntos del guion. Si la red externa falla, el replay sigue disponible y el panel indica que la cotización no está disponible.

Una compra se considera demostrada cuando se puede seguir desde la señal y el umbral hasta el riesgo predefinido, la orden simulada, su salida y el PnL neto. **Paper en vivo** puede mostrar el estado de seguimiento de cierres diarios. Una nueva orden basada en una vela contemporánea no está garantizada durante la exposición.

[Captura de una salida simulada y su PnL](evidencia/demo-paper.png).
