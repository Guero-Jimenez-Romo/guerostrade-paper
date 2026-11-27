# Arquitectura y flujo de decisión

## Capas de la aplicación

```mermaid
flowchart LR
  UI["React / TypeScript<br/>Panel local"] -->|"REST autenticada"| GW["Flask<br/>Gateway en 127.0.0.1"]
  GW -->|"GET HTTPS público"| MX["MEXC Spot<br/>OHLCV y cotizaciones"]
  GW --> RP["Replay comparativo<br/>Motor Python"]
  GW --> DEMO["Demo con SL y TP<br/>Simulador determinista"]
  GW --> PV["Paper en vivo<br/>Regla diaria SMA20"]
  RP -->|"JSON por loopback"| O["Ollama local<br/>Confirma o veta"]
  RP --> DB[("SQLite<br/>Ciclos y corridas")]
  PV --> DB2[("SQLite<br/>Experimento prospectivo")]
  DEMO --> D[("Insumos históricos<br/>Bitácora JSON encadenada")]
```

El navegador consulta el gateway mediante REST. El gateway mantiene separadas la lectura del mercado y la simulación de órdenes. El transporte de MEXC tiene host y métodos fijos, y admite solo las rutas públicas `klines` y `ticker/bookTicker`. El panel usa sondeo periódico. WebSocket con reconexión sigue pendiente. La cotización y las velas muestran estados de carga y error.

## Flujo para una decisión en Demo Paper

```mermaid
flowchart TD
  A["Pronóstico LSTM congelado a medianoche UTC"] --> B{"Supera el umbral de +0.20 %"}
  B -->|"No"| C["Mantener efectivo o gestionar la posición"]
  B -->|"Sí"| D{"Veto de cartera, stop, objetivo,<br/>RR y tamaño válidos"}
  D -->|"Bloquea entrada"| C
  D -->|"Acepta"| E["Compra virtual con costos"]
  E --> F["Salida por nivel, señal, riesgo,<br/>plazo o liquidación final"]
  C --> G["Bitácora y patrimonio"]
  F --> G
```

La Demo Paper se ejecuta en Python sobre insumos históricos y conserva el resultado reproducible. La interfaz presenta la secuencia. En el replay comparativo, la variante asistida pasa por Ollama local. El modelo recibe valores numéricos en JSON y devuelve una propuesta con aprobación, confianza declarada y razón. El servidor valida el esquema, conserva versión de prompt y evidencia, y aplica el veto vinculante. Para una nueva entrada asistida, Python vuelve a comprobar el umbral y exige una caída menor al 5 %. La bitácora distingue la propuesta del modelo de la aprobación efectiva. Una respuesta ausente o inválida veta nuevas entradas asistidas. El modelo carece de herramientas, claves, permiso para cambiar tamaños y acceso a órdenes.

## Rutas

| Método y ruta | Función |
|---|---|
| `POST /api/sesion` | Abre sesión local. La cookie es HttpOnly y SameSite Strict. |
| `GET /api/radar` | Bid y ask de seis pares públicos. |
| `GET /api/velas-btc` | OHLCV horario cerrado de BTC/USDT. |
| `GET /api/senales-spot` | Condiciones RSI, MACD, Bollinger y volumen de velas cerradas de un minuto. |
| `GET /api/demo` | Replay de riesgo con planes de entrada, operaciones, métricas y SHA-256. |
| `GET /api/estado`, `POST /api/control/{acción}` | Replay histórico y controles iniciar, pausar, detener y nueva corrida. |
| `GET /api/corridas`, `GET /api/corridas/{id}` | Corridas históricas archivadas. |
| `GET /api/paper-vivo`, `POST /api/paper-vivo/{acción}` | Estado y controles de la corrida diaria independiente. |
| `GET/POST /api/orden-real`, `GET/POST /api/v3/order` | Bloqueo explícito con HTTP 403. |

Las rutas de datos y los controles Paper requieren sesión local. Todos los datos externos se tratan como datos. El cliente recibe cotizaciones, resultados y la cookie local. La clave de sesión se genera fuera de Git y las credenciales del exchange quedan fuera del diseño de la entrega. La prueba de bloqueo también comprueba que un intento de consultar `order` ni siquiera inicializa el transporte.

El replay comparativo y el experimento en vivo guardan decisiones en bases locales. El reporte de demo encadena su evidencia con SHA-256. El verificador detecta cambios respecto a lo encadenado y reproduce la referencia local. Una cadena recalculada íntegramente por un tercero requiere cotejar la huella final con una copia confiable.
