import { useEffect, useState } from 'react';
import { VelasBtc, type Barra } from './VelasBtc';

type Cotizacion = { bid: string; ask: string; medio: string; spread_pb: number };
type Par = { simbolo: string; cotizacion: Cotizacion | null };
type Radar = { observado_ms: number; pares: Par[] };
const precio = new Intl.NumberFormat('es-MX', { maximumFractionDigits: 8 });
const hora = new Intl.DateTimeFormat('es-MX', { timeStyle: 'medium' });

export function Mercado({ api }: { api: (ruta: string) => Promise<Radar | Barra[]> }) {
  const [radar, setRadar] = useState<Radar>();
  const [error, setError] = useState(false);
  const [filtro, setFiltro] = useState('');
  useEffect(() => {
    let vigente = true;
    let siguiente: number;
    async function actualizar() {
      try {
        const datos = await api('radar') as Radar;
        if (vigente) { setRadar(datos); setError(false); }
      } catch { if (vigente) setError(true); }
      if (vigente) siguiente = window.setTimeout(actualizar, 12000);
    }
    void actualizar();
    return () => { vigente = false; clearTimeout(siguiente); };
  }, [api]);
  const vigentes = radar?.pares.filter(p => p.cotizacion).length ?? 0;
  return <section className="superficie radar">
    <div className="radar-cabecera">
      <div><h2>Radar de mercado</h2><p>MEXC Spot · cotizaciones públicas</p></div>
      <strong className={error ? 'baja' : 'sube'}>{error ? 'Actualización interrumpida' : radar ? vigentes + ' pares con cotización' : 'Consultando MEXC…'}</strong>
    </div>
    {radar && <p className="marca-tiempo">Última consulta {hora.format(radar.observado_ms)}{error ? ' · datos anteriores' : ''}</p>}
    <VelasBtc api={api} />
    <label htmlFor="filtrar-par">Buscar par</label>
    <input id="filtrar-par" placeholder="BTC, AAPLX…" value={filtro} onChange={e => setFiltro(e.target.value)} />
    <div className="tabla"><table>
      <thead><tr><th>Par</th><th>Precio medio</th><th>Mejor compra</th><th>Mejor venta</th><th>Spread (pb)</th></tr></thead>
      <tbody>{radar?.pares.filter(p => p.simbolo.includes(filtro.toUpperCase().trim())).map(({ simbolo, cotizacion: c }) =>
        <tr key={simbolo}><th scope="row">{simbolo}</th>{c ? <>
          <td>{precio.format(Number(c.medio))}</td><td>{precio.format(Number(c.bid))}</td>
          <td>{precio.format(Number(c.ask))}</td><td>{precio.format(c.spread_pb)}</td>
        </> : <td colSpan={4}>Sin cotización disponible</td>}</tr>)}</tbody>
    </table></div>
  </section>;
}

export function Sistema() {
  return <section className="superficie sistema">
    <h2>Fuente y ejecución</h2>
    <dl>
      <div><dt>Mercado</dt><dd>MEXC Spot, datos públicos</dd></div>
      <div><dt>Órdenes</dt><dd>Simulación local Paper</dd></div>
      <div><dt>Conexión privada al exchange</dt><dd>Sin credenciales</dd></div>
      <div><dt>Envío de órdenes reales</dt><dd>Bloqueado</dd></div>
    </dl>
  </section>;
}
