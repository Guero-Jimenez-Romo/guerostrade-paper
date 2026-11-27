# GuerosTrade Paper

GuerosTrade es un laboratorio local de trading algorítmico para BTC/USDT Spot. El panel consulta datos públicos de MEXC, simula órdenes y muestra la evidencia que explica cada decisión. La versión académica admite únicamente ejecución Paper.

## Arranque en un comando

Requisitos: macOS o Linux, Python 3.12, Node.js 24 con npm y conexión a internet para la primera instalación y las consultas a MEXC.

```bash
./Iniciar-Paper.command
```

Abre [GuerosTrade Paper](http://127.0.0.1:18767/). El lanzador imprime la ruta a la clave del panel local, generada en `work/paper/clave.txt`. El servicio escucha solo en loopback. El argumento opcional cambia el puerto, por ejemplo `./Iniciar-Paper.command 19767`. El archivo `.env.example` documenta `GUEROSTRADE_MODO=paper` para quien configura el entorno manualmente. La app no solicita claves de MEXC.

Ollama es opcional para el replay comparativo. Para probar su intervención, instala Ollama, ejecuta `ollama pull qwen2.5:0.5b` y deja el servicio local en el puerto 11434. Si falla, el simulador veta nuevas compras de la variante asistida y deja constancia en Auditoría. La Demo Paper usa pronósticos congelados y funciona con los datos históricos del repositorio aunque se interrumpa la cotización en vivo.

## Qué mostrar al profesor

| Vista | Evidencia |
|---|---|
| Mercado | Cotizaciones de seis pares Spot y velas cerradas de BTC/USDT de una hora con SMA20. |
| Señales | RSI, cruce MACD, Bollinger y volumen para seis pares. Resalta condiciones cumplidas y admite filtro por coincidencias. |
| Demo Paper | Replay de 24 sesiones con tamaño por riesgo, SL, TP, costos, operaciones y PnL neto. Conserva la cotización pública actual en pantalla. |
| Cerebro | Mapa 3D interactivo de los pronósticos LSTM, la regla, Ollama y el control de riesgo. |
| Cartera Paper / Auditoría | Replay comparativo histórico con y sin Ollama, resultados por ciclo y corridas archivadas. |
| Paper en vivo | Experimento prospectivo diario SMA20. Guarda el resultado en una bitácora propia cuando llega la ventana UTC prevista. |
| Sistema | Fuente pública y estado de ejecución Paper. |

En **Demo Paper**, selecciona **Ver caso trazado** y después **Siguiente ciclo**. Se muestra una compra del 1 de marzo de 2025 y su salida al objetivo el 2 de marzo, con **+953.87 USDT netos**. El botón **Iniciar replay** reproduce los 24 ciclos en aproximadamente diez minutos y **Exportar bitácora** descarga el resultado completo. [Guion de la demo](docs/DEMO.md).

## Resultados

| Evidencia | Periodo | Resultado |
|---|---|---|
| Replay con riesgo de la demo | 23 feb.–18 mar. de 2025 UTC, 24 sesiones de validación | +738.22 USDT netos, +1.48 %, 5 operaciones cerradas y 73.56 USDT de costos estimados. |
| Evaluación reservada del protocolo original | 9 ene.–25 nov. de 2026 UTC, 321 sesiones sin usar en el ajuste original | LSTM −28.03 %, comprar y mantener −33.84 %, efectivo 0.00 %. El RMSE de la LSTM quedó ligeramente por encima del pronóstico cero. |

Los periodos usan reglas de ejecución diferentes. El replay con SL y TP sirve para demostrar el flujo y el costo de las órdenes. La prueba reservada evalúa el protocolo original y mantiene su conclusión desfavorable. [Informe de estrategia](docs/ESTRATEGIA.md) · [Reporte de ML](docs/MODELO.md).

## Arquitectura y código

React/TypeScript presenta la información. Flask valida la sesión y media las consultas. Python ejecuta la lógica y SQLite conserva las carteras y ciclos persistentes. El acceso a MEXC se restringe a solicitudes GET de datos públicos y la app rechaza la configuración real y las rutas de órdenes reales. [Diagramas, rutas y decisiones de seguridad](docs/ARQUITECTURA.md).

```
paper/                 Gateway, datos, replay, Paper en vivo y UI
docs/                  Arquitectura, estrategia, modelo y guion de demo
scripts/               Captura de velas, contrastes y verificación
work/ml/               Insumos históricos de la demo y resultados públicos agregados
.github/workflows/     CI de Python y TypeScript
```

## Pruebas y reproducción

```bash
.venv-paper/bin/python -m unittest discover
npm --prefix paper/ui ci
npm --prefix paper/ui run build
.venv-paper/bin/python -m scripts.contrastar_demo
.venv-paper/bin/python -m scripts.verificar_bitacora work/ml/resultado-demo.json
```

La CI ejecuta pruebas en Python 3.12 y verifica tipos y compilación de la interfaz en Node.js 24. La bitácora de la demo incluye un encadenamiento SHA-256 para comprobar su integridad. El cálculo se repite sobre los archivos históricos del repositorio. La obtención opcional de OHLCV se ejecuta con `python -m scripts.capturar_velas`.

## Versiones y avances

| Versión | Avances |
|---|---|
| 0.1 · Laboratorio inicial | Radar público de MEXC, replay de BTC/USDT, tres carteras y auditoría SQLite. |
| 0.2 · Panel de experimentación | Paper en vivo, señales de un minuto, Cerebro 3D interactivo y archivo de corridas. |
| 1.0.0 · Entrega académica | Bloqueo comprobable de órdenes reales, velas horarias con SMA20, demo con SL/TP y PnL, bitácora verificable, presentación e informes. |

Las dos primeras filas describen hitos del prototipo anterior a la creación del repositorio. El Git de entrega comienza con la versión académica 1.0.0.

## Límites de la evidencia

La demo combina mercado en vivo con órdenes de replay rotuladas como históricas. La estrategia prospectiva trabaja con cierres diarios y no garantiza una decisión durante diez minutos. El ensayo con SL/TP no se ha validado fuera de muestra. Las observaciones no prueban rentabilidad futura.
