import { useEffect, useState } from 'react';

type Cartera = { patrimonio: string; efectivo: string; btc: string; costos: string; caida_maxima: number };
type Decision = { sesion: string; observado_utc: string; cierre: number; sma20: number; accion: string; motivo: string; precio_simulado: string | null };
type Estado = { modo: string; error: string | null; cartera: Cartera; pasiva: Cartera; protocolo: { inicio: string; fin: string; esperadas: number; registradas: number }; decisiones: Decision[] };
const num = new Intl.NumberFormat('es-MX', { maximumFractionDigits: 8 });
const hora = new Intl.DateTimeFormat('es-MX', { dateStyle: 'short', timeStyle: 'medium', timeZone: 'UTC' });
const estados: Record<string, string> = { pausado: 'En pausa', activo: 'Activo', detenido: 'Detenido', terminado: 'Periodo completo', incompleto: 'Periodo incompleto' };

const diaMs = 86_400_000;
const minutoMs = 60_000;
const capital = 50_000;
const porcentaje = new Intl.NumberFormat('es-MX', { style: 'percent', maximumFractionDigits: 2 });
const local = new Intl.DateTimeFormat('es-MX', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'America/Mexico_City',
});

function cobertura(estado: Estado, ahora: number) {
  const registradas = new Set(estado.decisiones.map(d => d.sesion));
  const inicio = Date.parse(estado.protocolo.inicio + 'T00:00:00Z');
  const faltantes: string[] = [];
  let proxima: number | undefined;
  for (let i = 0; i < estado.protocolo.esperadas; i += 1) {
    const cierre = inicio + i * diaMs;
    const fecha = new Date(cierre).toISOString().slice(0, 10);
    if (registradas.has(fecha)) continue;
    const apertura = cierre + diaMs + 5 * minutoMs;
    if (ahora >= apertura + 55 * minutoMs) faltantes.push(fecha);
    else if (proxima === undefined) proxima = apertura;
  }
  return { faltantes, proxima };
}

function descargar(estado: Estado) {
  const datos = { mercado: 'MEXC Spot BTCUSDT', modo_ejecucion: 'Paper local',
    exportado_utc: new Date().toISOString(), estado };
  const url = URL.createObjectURL(new Blob([JSON.stringify(datos, null, 2)], { type: 'application/json' }));
  const enlace = document.createElement('a');
  enlace.href = url;
  enlace.download = 'guerostrade-btc-paper-prospectivo.json';
  enlace.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function PaperVivo({ api }: { api: (ruta: string, datos?: object) => Promise<Estado> }) {
  const [estado, setEstado] = useState<Estado>();
  const [error, setError] = useState('');
  const [pendiente, setPendiente] = useState(false);
  useEffect(() => {
    let vigente = true;
    let siguiente: number;
    async function actualizar() {
      try {
        const datos = await api('paper-vivo');
        if (vigente) { setEstado(datos); setError(''); }
      } catch { if (vigente) setError('No se pudo leer la corrida Paper en vivo.'); }
      if (vigente) siguiente = window.setTimeout(actualizar, 3000);
    }
    void actualizar();
    return () => { vigente = false; clearTimeout(siguiente); };
  }, [api]);

  async function controlar(accion: string) {
    setPendiente(true);
    try {
      await api('paper-vivo/' + accion, {});
      setEstado(await api('paper-vivo'));
      setError('');
    } catch { setError('No se pudo aplicar el control.'); }
    finally { setPendiente(false); }
  }

  const cerrado = estado?.modo === 'terminado' || estado?.modo === 'incompleto';

  const ahora = Date.now();
  const registro = estado && cobertura(estado, ahora);
  const retorno = estado ? Number(estado.cartera.patrimonio) / capital - 1 : 0;
  const pasivo = estado ? Number(estado.pasiva.patrimonio) / capital - 1 : 0;

  return <section className="superficie">
    <h2>Paper en vivo · BTCUSDT</h2>
    <p>Saldo virtual. La regla de referencia compara el último cierre diario con la SMA20.</p>
    <p className="marca-tiempo">Una decisión por cierre, de 00:05 a 00:59 UTC. Comisión y deslizamiento simulados de 0,05 % por lado, cada uno.</p>
    {(error || estado?.error) && <p className="error" role="alert">{error || estado?.error}</p>}
    {estado && <>
      <div className="controles">
        <strong>{estados[estado.modo]}</strong>
        <button className="primario" disabled={pendiente || cerrado || estado.modo === 'activo'} onClick={() => void controlar('iniciar')}>Iniciar Paper en vivo</button>
        <button disabled={pendiente || estado.modo !== 'activo'} onClick={() => void controlar('pausar')}>Pausar</button>
        <button disabled={pendiente || cerrado || estado.modo === 'detenido'} onClick={() => void controlar('detener')}>Detener</button>
      </div>
      <p className="marca-tiempo">{estado.protocolo.registradas} de {estado.protocolo.esperadas} cierres documentados · {estado.protocolo.inicio} a {estado.protocolo.fin} UTC</p>
      {registro?.proxima !== undefined && <p className="marca-tiempo">
        {ahora >= registro.proxima ? 'Ventana de captura abierta' :
          'Próxima captura ' + local.format(registro.proxima) + ' · Ciudad de México'}
      </p>}
      {!!registro?.faltantes.length && <details className="marca-tiempo">
        <summary>{registro.faltantes.length} cierres con ventana vencida y sin registro</summary>
        <p>{registro.faltantes.join(', ')}</p>
      </details>}
      <dl>
        <div><dt>Retorno SMA20</dt><dd>{porcentaje.format(retorno)}</dd></div>
        <div><dt>Retorno comprar y mantener</dt><dd>{porcentaje.format(pasivo)}</dd></div>
        <div><dt>Caída máxima SMA20</dt><dd>{porcentaje.format(estado.cartera.caida_maxima)}</dd></div>
        <div><dt>Referencia comprar y mantener</dt><dd>{num.format(Number(estado.pasiva.patrimonio))} USDT</dd></div>
        <div><dt>Referencia efectivo</dt><dd>50,000 USDT</dd></div>
        <div><dt>Patrimonio virtual</dt><dd>{num.format(Number(estado.cartera.patrimonio))} USDT</dd></div>
        <div><dt>Efectivo virtual</dt><dd>{num.format(Number(estado.cartera.efectivo))} USDT</dd></div>
        <div><dt>Posición virtual</dt><dd>{num.format(Number(estado.cartera.btc))} BTC</dd></div>
        <div><dt>Comisiones simuladas</dt><dd>{num.format(Number(estado.cartera.costos))} USDT</dd></div>
      </dl>
      {estado.modo === 'terminado' && <p className="marca-tiempo">
        {retorno > 0 && retorno > pasivo && estado.cartera.caida_maxima <= 0.15
          ? 'Resultado final: cumple los criterios para revisión.'
          : 'Resultado final: la regla queda en Paper.'}
      </p>}
      <div className="radar-cabecera">
        <h3>Decisiones registradas</h3>
        <button onClick={() => descargar(estado)}>Exportar evidencia</button>
      </div>
      {estado.decisiones.length ? <div className="tabla"><table>
        <thead><tr><th>Cierre UTC</th><th>Consulta UTC</th><th>Cierre</th><th>SMA20</th><th>Acción</th><th>Motivo</th><th>Precio simulado</th></tr></thead>
        <tbody>{estado.decisiones.map(d => <tr key={d.sesion}>
          <td>{d.sesion}</td><td>{hora.format(new Date(d.observado_utc))}</td>
          <td>{num.format(d.cierre)}</td><td>{num.format(d.sma20)}</td><td>{d.accion}</td><td>{d.motivo}</td>
          <td>{d.precio_simulado ? num.format(Number(d.precio_simulado)) : '—'}</td>
        </tr>)}</tbody>
      </table></div> : <p>Aún no hay decisiones registradas.</p>}
    </>}
  </section>;
}
