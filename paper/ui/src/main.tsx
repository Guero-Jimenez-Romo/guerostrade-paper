import { FormEvent, useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './tema.css';
import { Mercado, Sistema } from './Mercado';
import { SenalesSpot } from './SenalesSpot';
import { PaperVivo } from './PaperVivo';
import { Cerebro } from './Cerebro';
import { DemoPaper } from './DemoPaper';

const nombres = { sin_llm: 'Regla sin LLM', con_llm: 'Regla con Ollama', pasiva: 'Comprar y mantener' };
const colores = { sin_llm: '#76dfcb', con_llm: '#c6a8ff', pasiva: '#eec07a' };
type Nombre = keyof typeof nombres;
type Cartera = { patrimonio: string; efectivo: string; btc: string; caida_maxima: number; costos: string; operaciones: number };
type Ciclo = { fecha: string; ejecucion_utc: string; precio: number; pronostico: number; ollama: { estado: string; aprobar: boolean; confianza?: number | null; razon?: string | null; veto_determinista?: boolean }; acciones: Record<Nombre, string[]>; carteras: Record<Nombre, Cartera> };
type Estado = { modo: string; siguiente: number; total: number; carteras: Record<Nombre, Cartera>; ciclos: Ciclo[]; eventos: { registrado_utc: string; tipo: string }[] };

type Corrida = { id: number; archivada_utc: string; modo: string; siguiente: number };
const fechaArchivo = new Intl.DateTimeFormat('es-MX', { dateStyle: 'short', timeStyle: 'short' });

const orden = Object.keys(nombres) as Nombre[];
const numero = new Intl.NumberFormat('es-MX', { maximumFractionDigits: 2, minimumFractionDigits: 2 });
const porcentaje = new Intl.NumberFormat('es-MX', { style: 'percent', maximumFractionDigits: 2, minimumFractionDigits: 2 });
const estados: Record<string, string> = { activo: 'En ejecución', pausado: 'En pausa', detenido: 'Detenido', terminado: 'Completado' };
const acciones: Record<string, string> = { comprar: 'Comprar', vender: 'Vender', mantener: 'Mantener', saldo_o_minimo_insuficiente: 'Saldo o mínimo insuficiente' };

async function api(ruta: string, datos?: object) {
  const respuesta = await fetch('/api/' + ruta, datos ? {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(datos),
  } : undefined);
  if (!respuesta.ok) throw new Error(respuesta.status === 401 ? 'Acceso privado' : 'El servidor no completó la solicitud.');
  return respuesta.json();
}

function Grafico({ ciclos }: { ciclos: Ciclo[] }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas || !ciclos.length) return;
    const pintar = () => {
      const ancho = canvas.clientWidth, alto = canvas.clientHeight;
      if (!ancho || !alto) return;
      const escala = window.devicePixelRatio || 1;
      canvas.width = ancho * escala;
      canvas.height = alto * escala;
      const ctx = canvas.getContext('2d');
      if (!ctx) return;
      ctx.scale(escala, escala);
      const series = orden.map(n => [50000, ...ciclos.map(c => Number(c.carteras[n].patrimonio))]);
      const min = Math.min(...series.flat(), 49999), max = Math.max(...series.flat(), 50001);
      const x = (i: number) => 68 + i * (ancho - 84) / ciclos.length;
      const y = (v: number) => 16 + (max - v) * (alto - 36) / (max - min);
      ctx.font = '12px system-ui';
      for (let i = 0; i <= 4; i += 1) {
        const v = min + (max - min) * i / 4;
        ctx.strokeStyle = '#26334b';
        ctx.fillStyle = '#9eafc5';
        ctx.beginPath(); ctx.moveTo(65, y(v)); ctx.lineTo(ancho - 16, y(v)); ctx.stroke();
        ctx.fillText(Math.round(v).toLocaleString('es-MX'), 4, y(v) + 4);
      }
      series.forEach((valores, j) => {
        ctx.strokeStyle = colores[orden[j]];
        ctx.lineWidth = 2.2;
        if (orden[j] === 'con_llm') ctx.setLineDash([5, 4]);
        ctx.beginPath();
        valores.forEach((v, i) => i === 0 ? ctx.moveTo(x(i), y(v)) : ctx.lineTo(x(i), y(v)));
        ctx.stroke();
        ctx.setLineDash([]);
      });
    };
    const resize = new ResizeObserver(pintar);
    resize.observe(canvas);
    pintar();
    return () => resize.disconnect();
  }, [ciclos]);
  return ciclos.length ? <canvas ref={ref} aria-label="Evolución del patrimonio de las tres carteras" role="img" /> :
    <p className="vacio">Inicia el replay para ver el patrimonio por ciclo.</p>;
}

function App() {
  const [vista, setVista] = useState('Mercado');
  const [estado, setEstado] = useState<Estado>();
  const [privado, setPrivado] = useState(false);
  const [clave, setClave] = useState('');
  const [error, setError] = useState('');
  const [errorEstado, setErrorEstado] = useState(false);
  const [pendiente, setPendiente] = useState(false);
  const [corridas, setCorridas] = useState<Corrida[]>([]);
  const [seleccion, setSeleccion] = useState('');
  const [archivada, setArchivada] = useState<{ id: string; datos: Estado }>();
  const [errorArchivo, setErrorArchivo] = useState(false);

  useEffect(() => {
    if (vista !== 'Auditoría' || privado) return;
    let vigente = true;
    void api('corridas').then(datos => {
      if (vigente) { setCorridas(datos); setErrorArchivo(false); }
    }).catch(() => { if (vigente) setErrorArchivo(true); });
    return () => { vigente = false; };
  }, [vista, privado]);

  useEffect(() => {
    if (!seleccion || vista !== 'Auditoría' || privado) return;
    let vigente = true;
    void api('corridas/' + seleccion).then(datos => {
      if (vigente) { setArchivada({ id: seleccion, datos }); setErrorArchivo(false); }
    }).catch(() => { if (vigente) setErrorArchivo(true); });
    return () => { vigente = false; };
  }, [seleccion, vista, privado]);

  useEffect(() => {
    let activo = true;
    let consultando = false;
    async function actualizar() {
      if (consultando) return;
      consultando = true;
      try {
        const datos = await api('estado');
        if (activo) { setEstado(datos); setPrivado(false); setErrorEstado(false); }
      } catch (e) {
        if (!activo) return;
        if (e instanceof Error && e.message === 'Acceso privado') setPrivado(true);
        else setErrorEstado(true);
      } finally {
        consultando = false;
      }
    }
    function actualizarAlVolver() {
      if (!privado && document.visibilityState === 'visible') void actualizar();
    }
    void actualizar();
    const timer = window.setInterval(actualizarAlVolver, 1500);
    document.addEventListener('visibilitychange', actualizarAlVolver);
    return () => {
      activo = false;
      window.clearInterval(timer);
      document.removeEventListener('visibilitychange', actualizarAlVolver);
    };
  }, [privado]);

  async function entrar(evento: FormEvent) {
    evento.preventDefault(); setPendiente(true); setError('');
    try {
      await api('sesion', { clave });
      setClave(''); setPrivado(false);
    } catch { setError('La clave local no coincide.'); }
    finally { setPendiente(false); }
  }

  async function controlar(accion: string) {
    setPendiente(true); setError('');
    try { await api('control/' + accion, {}); setEstado(await api('estado')); }
    catch { setError('El control no se pudo aplicar.'); }
    finally { setPendiente(false); }
  }

  const cerrado = estado?.modo === 'detenido' || estado?.modo === 'terminado';
  const ultima = estado?.ciclos.at(-1);
  const progresoReplay = estado && (estados[estado.modo] + ' · ' + estado.siguiente + '/' + estado.total);
  const notaReplay = {
    activo: 'El replay sigue en el servidor local mientras navegas por el panel.',
    pausado: 'Paper en vivo sigue el mercado por separado.',
    detenido: 'El replay se detuvo. Nueva corrida guarda su avance en Auditoría y vuelve a empezar.',
    terminado: 'El replay completó sus ciclos. Nueva corrida guarda los resultados en Auditoría y vuelve a empezar.',
  }[estado?.modo ?? ''];

  const estadoAuditoria = seleccion ? (archivada?.id === seleccion ? archivada.datos : undefined) : estado;

  return <main>
    <header>
      <div className="identidad"><div className="marca" aria-hidden="true">G</div><div><h1>GuerosTrade</h1><p>Laboratorio Paper · BTCUSDT Spot</p></div></div>
      <div className="modo">Solo simulación</div>
    </header>
    {error && <p className="error" role="alert">{error}</p>}
    {errorEstado && <p className="error" role="status">Sin conexión con el servidor local. Mostrando el último estado disponible.</p>}
    {privado ? <form className="superficie acceso" onSubmit={entrar}>
      <h2>Entrar al panel local</h2>
      <label htmlFor="clave">Clave del laboratorio</label>
      <input id="clave" type="password" autoComplete="current-password" required value={clave} onChange={e => setClave(e.target.value)} />
      <button className="primario" disabled={pendiente}>Entrar</button>
    </form> : estado ? <div className="espacio">
      <nav aria-label="Vistas de GuerosTrade">
        {['Mercado', 'Demo Paper', 'Señales', 'Paper en vivo', 'Cartera Paper', 'Cerebro', 'Auditoría', 'Sistema'].map(v =>
          <button key={v} aria-pressed={vista === v} aria-label={v}
            aria-describedby={v === 'Cartera Paper' ? 'progreso-replay' : undefined}
            onClick={() => setVista(v)}>
            {v}
            {v === 'Cartera Paper' && <small id="progreso-replay" className="progreso-replay">
              {errorEstado ? 'Último estado · ' : ''}{progresoReplay}
            </small>}
          </button>)}
      </nav>
      <div className="vista">
      {vista === 'Mercado' && <Mercado api={api} />}
      {vista === 'Demo Paper' && <DemoPaper api={api} />}
      {vista === 'Señales' && <SenalesSpot api={api} />}
      {vista === 'Paper en vivo' && <PaperVivo api={api} />}
      {vista === 'Sistema' && <Sistema />}
      {vista === 'Cerebro' && <Cerebro />}
      {vista === 'Cartera Paper' && <>
      <section className="superficie operacion">
        <div>
          <h2>Replay histórico · {estados[estado.modo]}</h2>
          <p aria-live="polite">{estado.siguiente} de {estado.total} ciclos{ultima ? ' · Último día ' + ultima.fecha : ''}</p>
          <p className="marca-tiempo">{notaReplay}</p>
        </div>
        <div className="controles">
          {cerrado
            ? <button className="primario" disabled={pendiente} onClick={() => void controlar('nueva')}>Nueva corrida</button>
            : <>
              <button className="primario" disabled={pendiente || estado.modo === 'activo'}
                onClick={() => void controlar('iniciar')}>{estado.siguiente ? 'Reanudar' : 'Iniciar'}</button>
              <button disabled={pendiente || estado.modo !== 'activo'} onClick={() => void controlar('pausar')}>Pausar</button>
              <button disabled={pendiente} onClick={() => void controlar('detener')}>Detener</button>
            </>}
        </div>
      </section>
      <section className="carteras" aria-label="Comparación de carteras">
        {orden.map(n => {
          const c = estado.carteras[n], rendimiento = Number(c.patrimonio) / 50000 - 1;
          return <article className="superficie tarjeta" key={n}>
            <h2><span className={'punto ' + n} />{nombres[n]}</h2>
            <strong>{numero.format(Number(c.patrimonio))} <small>USDT</small></strong>
            <span className={rendimiento < 0 ? 'baja' : 'sube'}>{porcentaje.format(rendimiento)}</span>
            <dl><div><dt>Caída máxima</dt><dd>{porcentaje.format(c.caida_maxima)}</dd></div><div><dt>Operaciones</dt><dd>{c.operaciones}</dd></div><div><dt>Costos</dt><dd>{numero.format(Number(c.costos))} USDT</dd></div></dl>
          </article>;
        })}
      </section>
      <section className="superficie grafico"><h2>Patrimonio en USDT</h2><Grafico ciclos={estado.ciclos} /></section>
      </>}
      {vista === 'Auditoría' && <section className="superficie historial">
        <h2>Registro de ciclos</h2>
        <div className="seleccionar-corrida">
          <label htmlFor="corrida-auditoria">Corrida</label>
          <select id="corrida-auditoria" value={seleccion} onChange={e => { setErrorArchivo(false); setSeleccion(e.target.value); }}>
            <option value="">Corrida actual</option>
            {corridas.map(c => <option key={c.id} value={c.id}>
              {estados[c.modo]} · {c.siguiente} ciclos · {fechaArchivo.format(new Date(c.archivada_utc.replace(' ', 'T') + 'Z'))}
            </option>)}
          </select>
        </div>
        {errorArchivo && <p className="error" role="status">No se pudo cargar el historial de corridas.</p>}
        {!estadoAuditoria && !errorArchivo && <p role="status">Cargando corrida…</p>}
        {estadoAuditoria?.ciclos.length === 0 && <p className="vacio">Esta corrida todavía no tiene ciclos registrados.</p>}
        {!!estadoAuditoria?.ciclos.length && <div className="tabla"><table>
          <thead><tr><th>Fecha UTC</th><th>Apertura 01:00</th><th>Pronóstico</th><th>Ollama</th><th>Sin LLM</th><th>Con LLM</th><th>Pasiva</th></tr></thead>
          <tbody>{[...estadoAuditoria.ciclos].reverse().map(c => <tr key={c.fecha}>
            <td>{c.fecha}</td><td>{numero.format(c.precio)}</td><td>{porcentaje.format(c.pronostico)}</td>
            <td>{c.ollama.estado === 'ok' ? (c.ollama.aprobar ? 'Propone aprobar' : 'Veta') : c.ollama.estado.replaceAll('_', ' ')}
              {typeof c.ollama.confianza === 'number' && <small> · {porcentaje.format(c.ollama.confianza)} de confianza declarada</small>}
              {c.ollama.veto_determinista && <div className="baja">Veto del motor por umbral o límite de riesgo</div>}
              {c.ollama.razon && <div>{c.ollama.razon}</div>}</td>
            {orden.map(n => <td key={n}>{c.acciones[n].map(a => acciones[a] ?? a).join(' · ')}</td>)}
          </tr>)}</tbody>
        </table></div>}
      </section>}
    </div></div> : <p role="status">Conectando con el laboratorio…</p>}
  </main>;
}

createRoot(document.getElementById('root')!).render(<App />);
