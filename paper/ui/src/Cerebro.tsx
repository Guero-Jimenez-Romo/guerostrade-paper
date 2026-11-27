import { useState } from 'react';
import evidencia from './evidencia-cerebro.json';
import { RedCerebro } from './RedCerebro';

const etapas = [
  { nombre: 'Datos', detalle: 'Se calculan 20 retornos a partir de cierres diarios consecutivos de MEXC. El escalador se ajustó con los datos de entrenamiento y se conserva para aplicar el mismo tratamiento a datos nuevos.' },
  { nombre: 'LSTM', detalle: 'Cinco redes de 16 unidades recorren la secuencia de retornos. Se promedian sus cinco salidas para estimar el retorno del día siguiente. Durante el replay se usan pronósticos guardados con los pesos congelados.' },
  { nombre: 'Regla', detalle: 'La estrategia considera abrir una posición larga solo si el retorno estimado supera +0,20 %. Una posición abierta puede cerrarse si deja de cumplirse esa condición.' },
  { nombre: 'Ollama', detalle: 'En la variante con LLM, Ollama recibe la fecha, el pronóstico y la caída de esa cartera. Su respuesta puede confirmar una nueva entrada candidata. Para operar también se exige que la regla y los límites lo permitan.' },
  { nombre: 'Riesgo y ejecución', detalle: 'El simulador limita la asignación al 25 % por entrada y frena nuevas posiciones al llegar al límite de caída de 15 %. Usa precios de MEXC de las 01:00 UTC, contabiliza comisiones simuladas y registra la decisión final.' },
];
const pct = new Intl.NumberFormat('es-MX', { style: 'percent', maximumFractionDigits: 3 });
const usd = new Intl.NumberFormat('es-MX', { maximumFractionDigits: 2, minimumFractionDigits: 2 });

export function Cerebro() {
  const [etapa, setEtapa] = useState<number | null>(null);
  const [ejemplo, setEjemplo] = useState(0);
  const ciclo = evidencia.ejemplos[ejemplo];
  return <section className="superficie cerebro">
    <h2>Cerebro</h2>
    <p>Explora cómo GuerosTrade convierte los datos de BTCUSDT en una decisión simulada.</p>
    <RedCerebro etapas={etapas} etapa={etapa} seleccionar={setEtapa} />
    <div className="flujo-cerebro selector-cerebro" role="group" aria-label="Etapas de una decisión">
      {etapas.map((e, i) => <button type="button" key={e.nombre} aria-pressed={i === etapa} onClick={() => setEtapa(i)}>
        <span className="nodo-cerebro" aria-hidden="true" /><span>{e.nombre}</span>
      </button>)}
    </div>
    <div className="evidencia-cerebro">
      <article>
        <h3>Decisión del replay histórico</h3>
        <label htmlFor="ciclo-cerebro">Fecha del ciclo UTC</label>
        <select id="ciclo-cerebro" value={ejemplo} onChange={e => setEjemplo(Number(e.target.value))}>
          {evidencia.ejemplos.map((c, i) => <option key={c.fecha} value={i}>{c.fecha}</option>)}
        </select>
        <dl>
          <div><dt>Pronóstico LSTM</dt><dd>{pct.format(ciclo.pronostico)}</dd></div>
          <div><dt>Regla de entrada</dt><dd>{ciclo.pronostico > 0.002 ? 'Supera +0,20 %' : 'Por debajo o igual al umbral'}</dd></div>
          <div><dt>Confirmación de Ollama</dt><dd>{ciclo.ollama.estado === 'ok' ? (ciclo.ollama.aprobar ? 'Aprueba' : 'Rechaza') : 'Sin respuesta válida'}</dd></div>
          <div><dt>Decisión con Ollama</dt><dd>{ciclo.acciones.con_llm.join(' · ')}</dd></div>
          <div><dt>Precio de referencia 01:00 UTC</dt><dd>{usd.format(ciclo.precio)} USDT</dd></div>
        </dl>
      </article>
      <article>
        <h3>Evaluación reservada de la LSTM</h3>
        <p>{evidencia.prueba.cantidad} sesiones · {evidencia.prueba.desde} a {evidencia.prueba.hasta}</p>
        <dl>
          <div><dt>RMSE LSTM</dt><dd>{pct.format(evidencia.lstm.rmse)}</dd></div>
          <div><dt>RMSE retorno cero</dt><dd>{pct.format(evidencia.referencia.rmse)}</dd></div>
          <div><dt>Acierto direccional LSTM</dt><dd>{pct.format(evidencia.lstm.acierto_direccional)}</dd></div>
        </dl>
        <p className="marca-tiempo">La corrida Paper en vivo usa la regla SMA20. La LSTM se usa en el laboratorio y sus pesos no se actualizan con las cotizaciones del panel.</p>
      </article>
    </div>
  </section>;
}
