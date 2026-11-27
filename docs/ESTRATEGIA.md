# Estrategia de demostración y riesgo

## Hipótesis y alcance

La hipótesis es que un pronóstico positivo suficientemente grande puede identificar recorridos alcistas en BTC/USDT. El mayor riesgo aparece en mercados laterales, caídas sostenidas o huecos de precio. La implementación académica se limita a **long en Spot**, donde el bot mantiene BTC o efectivo. Un corto requeriría préstamo o derivados, con costos, liquidación y reglas fuera de este experimento.

## Entrada, invalidación y salida

- Al cierre UTC se consume un pronóstico congelado construido con datos hasta el cierre anterior. Se evalúa la compra virtual a la apertura de las 01:00 UTC si el retorno previsto supera **+0.20 %**.
- Se calcula ATR14 de Wilder con 20 velas diarias previas. El SL se fija a **1.5 ATR** debajo del precio de entrada ajustado y el TP a **3 ATR** por encima. La entrada requiere **RR neto ≥ 1**.
- El tamaño usa la menor cantidad entre **1 % de riesgo previsto sobre patrimonio**, **25 % de exposición con costo** y el saldo disponible. Redondea a 0.000001 BTC y exige un nominal mínimo simulado de 5 USDT. Se admite una posición a la vez.
- El motor considera stop y objetivo de una posición vigente durante la primera hora UTC. A las 01:00 evalúa los límites de cartera y, si corresponde, la señal contraria. Durante las velas horarias posteriores, cuando ambos niveles caen en la misma vela, prevalece el stop. Si la apertura salta el stop se usa la apertura como referencia. Una salida por objetivo usa el nivel fijado. Si sigue abierta, liquida al final de la quinta sesión como máximo o al cierre del replay.
- Una caída de **10 %** o **tres operaciones perdedoras consecutivas** bloquea nuevas entradas en el replay. También se aplica un límite diario de **2 %** al corte de decisión. Los límites observados son discretos y una brecha puede superar el riesgo planeado. **Pausar** congela la reproducción didáctica. **Detener** en Cartera Paper y Paper en vivo suspende sus respectivas simulaciones.
- Cada lado suma **5 pb de comisión** sobre el precio simulado. Cada precio incorpora **1 pb de medio spread** y **5 pb de deslizamiento adverso**. Las tasas del replay son supuestos fijos. La referencia no usa el spread histórico del libro, que no forma parte del archivo OHLCV.

La hora de una salida activada por SL o TP identifica la vela de una hora que disparó el nivel. El dato agregado no permite conocer el segundo ni la secuencia intrahoraria. Las compras y las salidas por señal a las 01:00 usan la apertura de esa vela. Las salidas incluyen el PnL neto de las comisiones de compra y venta. El costo de precio ya está incorporado al precio simulado.

## Resultados y unidades

Resultados reproducibles de **24 sesiones de validación** entre 23 feb. y 18 mar. de 2025 UTC. Capital inicial de **50,000 USDT**.

| Métrica | Valor |
|---|---:|
| PnL neto | +738.22 USDT |
| Retorno neto | +1.48 % |
| Costos totales modelados | 73.56 USDT |
| Operaciones cerradas | 5 |
| Acierto | 80.00 % |
| IC Wilson 95 % del acierto | 37.55 % a 96.38 % |
| Expectativa | +147.64 USDT por operación cerrada |
| Profit factor | 2.48 |
| Caída máxima al cierre | 1.00 % |
| Sharpe anualizado, riesgo libre 0, 365 días | 2.85 |

Con una muestra de 5 operaciones y sin corrección por dependencia entre ellas, las métricas son descriptivas. El RR y el acierto de equilibrio varían por entrada. En el ejemplo del **1 de marzo** el RR neto fue **1.93**, el acierto de equilibrio **34.16 %**, el riesgo previsto **495.00 USDT** y el PnL observado en replay **+953.87 USDT**.

El código de la demo y el cálculo de sus métricas comparten la misma simulación. El replay comparativo con Ollama y la corrida prospectiva SMA20 son experimentos distintos. El protocolo reservado original se ejecutó con asignación plena, comisión y sin SL/TP ni deslizamiento. La variante con riesgo requiere una evaluación futura propia antes de afirmar desempeño fuera de muestra. [Bitácora reproducible](../work/ml/resultado-demo.json).
