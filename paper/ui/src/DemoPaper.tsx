import { useEffect, useState } from 'react';

type Orden = {
  lado: 'compra' | 'venta'; motivo: string; instante_ms: number; precio: string; cantidad: string;
  comision: string; costo_precio: string; pnl_neto: string | null; entrada_ms?: number;
  plan?: Record<'sl' | 'tp' | 'rr' | 'riesgo_estimado' | 'acierto_equilibrio', string>;
};
type Ciclo = {
  fecha: string; pronostico: number; motivo: string; atr: string; patrimonio: string;
  operaciones: Orden[]; sha256: string;
};
type Metricas = {
  pnl: string; capital_final: string; retorno: number; drawdown: number; costos: string;
  cerradas: number; win_rate: number | null; wilson_95: number[] | null; expectativa: number | null;
  profit_factor: number | null; sharpe_diario: number | null;
};
type Reporte = { ciclos: Ciclo[]; metricas: Metricas; sha256_final: string };
type Cotizacion = { observado_ms: number; pares: { simbolo: string; cotizacion: { bid: string; ask: string } | null }[] };
type Props = { api: (ruta: string) => Promise<Reporte | Cotizacion> };

const moneda = new Intl.NumberFormat('es-MX', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const pct = new Intl.NumberFormat('es-MX', { style: 'percent', maximumFractionDigits: 2 });
const num = new Intl.NumberFormat('es-MX', { maximumFractionDigits: 2 });
const hora = new Intl.DateTimeFormat('es-MX', { timeStyle: 'medium' });
const horarioUtc = new Intl.DateTimeFormat('es-MX', { timeZone: 'UTC', dateStyle: 'short', timeStyle: 'short', hourCycle: 'h23' });
const usdt = (x: string | number) => moneda.format(Number(x)) + ' USDT';

export function DemoPaper({ api }: Props) {
  const [reporte, setReporte] = useState<Reporte>();
  const [cotizacion, setCotizacion] = useState<Cotizacion>();
  const [error, setError] = useState(false);
  const [indice, setIndice] = useState(-1);
  const [corriendo, setCorriendo] = useState(false);
  const total = reporte?.ciclos.length ?? 0;
  const ciclo = reporte?.ciclos[indice];
  const agotado = indice >= total - 1 && total > 0;

  useEffect(() => {
    let vigente = true;
    void api('demo').then(datos => { if (vigente) setReporte(datos as Reporte); })
      .catch(() => { if (vigente) setError(true); });
    let timer: number;
    async function cotizar() {
      try {
        const datos = await api('radar');
        if (vigente) setCotizacion(datos as Cotizacion);
      } catch {
        if (vigente) setCotizacion(undefined);
      } finally {
        if (vigente) timer = window.setTimeout(cotizar, 12000);
      }
    }
    void cotizar();
    return () => { vigente = false; window.clearTimeout(timer); };
  }, [api]);

  useEffect(() => {
    if (!corriendo || agotado) return;
    const timer = window.setTimeout(() => setIndice(indice + 1), 25000);
    return () => window.clearTimeout(timer);
  }, [corriendo, agotado, indice]);

  function exportar() {
    if (!reporte) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(reporte, null, 2)], { type: 'application/json' }));
    const enlace = document.createElement('a');
    enlace.href = url;
    enlace.download = 'guerostrade-replay-riesgo-paper.json';
    enlace.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  const btc = cotizacion?.pares.find(par => par.simbolo === 'BTCUSDT')?.cotizacion;
  const metricas = reporte?.metricas;
  const operaciones = reporte?.ciclos.slice(0, indice + 1).flatMap(dia => dia.operaciones) ?? [];
  const cerradas = new Set(operaciones.flatMap(o => o.entrada_ms === undefined ? [] : [o.entrada_ms]));
  return <section className="superficie demo-paper">
    <h2>Demo Paper con riesgo por operación</h2>
    <p>{btc && cotizacion
      ? 'MEXC en vivo · BTC/USDT · compra ' + usdt(btc.bid) + ' · venta ' + usdt(btc.ask) + ' · ' + hora.format(cotizacion.observado_ms)
      : 'Cotización en vivo pendiente'}</p>
    <p className="marca-tiempo">Las órdenes del replay usan velas históricas de BTC/USDT. Duración de la reproducción automática: 10 minutos.</p>
    {error && <p className="error" role="alert">No se pudo cargar la demostración.</p>}
    <div className="controles demo-controles">
      <button className="primario" disabled={!reporte} onClick={() => {
        if (agotado) setIndice(-1);
        setCorriendo(agotado || !corriendo);
      }}>{corriendo && !agotado ? 'Pausar' : indice < 0 || agotado ? 'Iniciar replay' : 'Reanudar'}</button>
      <button disabled={!reporte || agotado} onClick={() => setIndice(indice + 1)}>Siguiente ciclo</button>
      <button disabled={!reporte} onClick={() => {
        const caso = reporte?.ciclos.findIndex(dia => dia.fecha === '2025-03-01') ?? -1;
        setCorriendo(false);
        setIndice(caso);
      }}>Ver caso trazado</button>
      <button disabled={!reporte} onClick={exportar}>Exportar bitácora</button>
    </div>
    {reporte && <p role="status">{indice + 1} de {total} ciclos{agotado ? ' · Completado' : ''}</p>}
    {ciclo && <div className="demo-evidencia">
      <h3>Decisión del {ciclo.fecha} UTC</h3>
      <p>{ciclo.motivo} · Pronóstico {pct.format(ciclo.pronostico)} · ATR {usdt(ciclo.atr)}</p>
      <p>Patrimonio {usdt(ciclo.patrimonio)} · PnL acumulado {usdt(Number(ciclo.patrimonio) - 50000)}</p>
      {ciclo.operaciones.map(o => <article key={o.instante_ms + o.lado} className="reglas-spot">
        <h4>{o.lado === 'compra' ? 'Compra simulada' : o.motivo}</h4>
        <p>{horarioUtc.format(o.instante_ms)} UTC · {o.cantidad} BTC · Precio {usdt(o.precio)}</p>
        {o.plan && <p>Stop {usdt(o.plan.sl)} · Objetivo {usdt(o.plan.tp)} · RR neto {num.format(Number(o.plan.rr))}
          {' · Riesgo estimado ' + usdt(o.plan.riesgo_estimado)}</p>}
        {o.pnl_neto !== null && <p>PnL neto {usdt(o.pnl_neto)}</p>}
      </article>)}
      <p className="marca-tiempo firma-demo"><span>SHA-256 del ciclo </span><code>{ciclo.sha256}</code></p>
    </div>}
    {operaciones.length > 0 && <section className="demo-evidencia">
      <h3>Operaciones simuladas</h3>
      <div className="tabla"><table><thead><tr><th>Hora UTC</th><th>Acción</th><th>Precio</th><th>Cantidad</th><th>Costo del lado</th><th>PnL neto</th></tr></thead>
        <tbody>{operaciones.map(o => <tr key={o.instante_ms + o.lado}><td>{horarioUtc.format(o.instante_ms)}</td>
          <td>{o.lado === 'compra' ? 'Compra' : o.motivo}</td><td>{usdt(o.precio)}</td><td>{o.cantidad} BTC</td>
          <td>{usdt(Number(o.comision) + Number(o.costo_precio))}</td>
          <td>{o.pnl_neto === null ? (cerradas.has(o.instante_ms) ? 'Ver salida' : 'Posición abierta') : usdt(o.pnl_neto)}</td></tr>)}</tbody></table></div>
    </section>}
    {agotado && metricas && <section className="demo-evidencia">
      <h3>Resultado neto del replay</h3>
      <dl>
        <div><dt>PnL / retorno</dt><dd>{usdt(metricas.pnl)} / {pct.format(metricas.retorno)}</dd></div>
        <div><dt>Costos</dt><dd>{usdt(metricas.costos)}</dd></div>
        <div><dt>Operaciones cerradas</dt><dd>{metricas.cerradas}</dd></div>
        <div><dt>Acierto, IC Wilson 95 %</dt><dd>{metricas.win_rate === null ? '—' : pct.format(metricas.win_rate)}
          {metricas.wilson_95 && ' · ' + metricas.wilson_95.map(p => pct.format(p)).join(' a ')}</dd></div>
        <div><dt>Expectativa por operación</dt><dd>{metricas.expectativa === null ? '—' : usdt(metricas.expectativa)}</dd></div>
        <div><dt>Profit factor</dt><dd>{metricas.profit_factor === null ? '—' : num.format(metricas.profit_factor)}</dd></div>
        <div><dt>Caída máxima al cierre</dt><dd>{pct.format(metricas.drawdown)}</dd></div>
        <div><dt>Sharpe anualizado</dt><dd>{metricas.sharpe_diario === null ? '—' : num.format(metricas.sharpe_diario)}</dd></div>
      </dl>
    </section>}
  </section>;
}
