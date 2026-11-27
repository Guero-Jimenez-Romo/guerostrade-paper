# Reporte del modelo BTC/USDT

## Objetivo y datos

Estimar el retorno del siguiente cierre diario y convertirlo en una señal long cuando supera **+0.20 %**. Las variables son los 20 retornos diarios previos conocidos al emitir. La LSTM procesa la secuencia de retornos. Algunas referencias lineales incorporan distancia a SMA20 y volatilidad20, calculadas sobre observaciones pasadas.

Fuente: velas públicas UTC de MEXC Spot de BTC/USDT, ETH/USDT y SOL/USDT. El ajuste usa las tres series. La evaluación económica reservada y la demo operan solo BTC/USDT.

| Conjunto | Objetivos UTC | Uso |
|---|---|---|
| TR | 22 ene. 2021–22 feb. 2025, 1,493 por activo | Ajuste de escala y pesos. |
| VA | 23 feb. 2025–8 ene. 2026, 320 por activo | Comparación de modelos y fijación de la regla. Los primeros 24 días se usan en la demo. |
| TE | 9 ene.–25 nov. 2026, 321 de BTC/USDT | Prueba reservada del protocolo congelado. |

La partición es temporal y sin mezclas al azar. No hubo embargo entre las particiones ni walk-forward con varios pliegues. Los cierres previos conocidos se arrastran como contexto para poder emitir al principio de cada periodo. Las filas reservadas se mantuvieron separadas del desarrollo y la entrega incluye resultados agregados.

## Modelo, referencias y decisión

Se promedian cinco LSTM de 16 unidades, con semillas 31, 47, 73, 89 y 101 y 840 actualizaciones por red. Los pesos y el escalador congelados se entregan junto con el manifiesto. Las referencias son retorno cero y cuatro modelos lineales, individuales o compartidos, con rezagos o con indicadores. El RMSE se mide en unidades de retorno diario y menor es mejor.

| Modelo en prueba reservada | RMSE | MAE | Acierto direccional |
|---|---:|---:|---:|
| LSTM | 0.02369768 | 0.01635049 | 48.91 % |
| Retorno cero | 0.02369072 | 0.01620380 | No aplicable |
| Lineal individual con rezagos | 0.02426712 | 0.01682793 | 45.48 % |
| Lineal individual con indicadores | 0.02421641 | 0.01682832 | 44.55 % |
| Lineal compartida con rezagos | 0.02401138 | 0.01665626 | 47.66 % |
| Lineal compartida con indicadores | 0.02383232 | 0.01651802 | 50.47 % |

La LSTM quedó por encima del RMSE de retorno cero y por debajo del acierto de la regresión compartida con indicadores. A una comisión de **0.05 % por lado**, la simulación reservada reportó **−28.03 %** para LSTM, **−33.84 %** para comprar y mantener y **0.00 %** para efectivo. Con **0.10 % por lado**, la LSTM obtuvo **−28.38 %**. La evaluación reservada advierte que no se modeló deslizamiento. [Cifras completas](../work/ml/evaluacion-btc/resultado.json).

## Contraste exploratorio del replay con riesgo

En 24 días de VA, la LSTM con el motor de la demo obtuvo **+1.48 %**. Las referencias descriptivas fueron **−14.60 %** en comprar y mantener con exposición plena, **−1.00 %** para SMA20 con el mismo motor de riesgo y **−1.41 %** de mediana en 500 calendarios aleatorios con el mismo número de señales candidatas. El **2 %** de los calendarios aleatorios igualó o superó el resultado LSTM en ese tramo. El cálculo tiene semilla fija, incluye los costos especificados para la demo y no constituye una prueba de significancia fuera de muestra. [Resultados del contraste](../work/ml/contraste-demo.json).

## Calibración y seguimiento

La LSTM emite un retorno, no una probabilidad calibrada. La confianza declarada por Ollama tampoco es una probabilidad validada. Para una versión probabilística se debe definir el evento (por ejemplo, TP antes que SL en cinco sesiones), entrenar y calibrar solo en datos pasados y publicar curva de confiabilidad y Brier en un periodo nuevo. No se ajustó el umbral usando la reserva ya observada.

La evidencia actual no acredita una ventaja fuera de muestra. Un estudio siguiente puede predefinir ventanillas walk-forward, purgar el horizonte de la etiqueta, controlar desempeño neto y comparar la regla LSTM, SMA20 y azar con igual régimen de costos. El método y sus umbrales deben fijarse antes de consultar el nuevo periodo.

[Protocolo original](PROTOCOLO_FINAL_BTC_MEXC.md) · [Cortes y datos](../work/ml/evaluacion-btc/cortes.json) · [Huella de artefactos](../work/ml/evaluacion-btc/manifest-congelado.json).
