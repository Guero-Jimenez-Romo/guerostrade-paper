import { useEffect, useState } from 'react';

type Condiciones = Record<string, boolean | null>;
type Lado = 'compra' | 'venta';
type Lectura = {
  simbolo: string;
  estado: string;
  senal: 'COMPRA' | 'VENTA' | 'SIN SEÑAL' | 'SIN DATOS';
  vela?: number;
  compra?: Condiciones;
  venta?: Condiciones;
};
type Respuesta = { observado_ms: number; pares: Lectura[] };

const reglas = {
  compra: ['RSI < 30', 'MACD cruza arriba', 'Cierre bajo banda inferior', 'Volumen bajo promedio'],
  venta: ['RSI > 70', 'MACD cruza abajo', 'Cierre sobre banda superior', 'Volumen sobre promedio'],
};
const titulos = { compra: 'Compra', venta: 'Venta / salida' };
const hora = new Intl.DateTimeFormat('es-MX', { timeStyle: 'medium' });

function contar(condiciones?: Condiciones) {
  return condiciones ? Object.values(condiciones).filter(valor => valor === true).length : 0;
}

function Reglas({ lado, lectura }: { lado: Lado; lectura: Lectura }) {
  const condiciones = lectura[lado];
  return <div className="reglas-spot">
    <h4>{titulos[lado]} <span>{condiciones ? contar(condiciones) + '/4 cumplidas' : 'Sin datos'}</span></h4>
    <ul>{reglas[lado].map(regla => {
      const valor = condiciones?.[regla];
      return <li key={regla} className={valor === true ? 'sube' : ''}>
        <span aria-hidden="true">{valor === true ? '✓' : valor === false ? '○' : '–'}</span>
        {regla}<small>{valor === true ? 'Cumplida' : valor === false ? 'Pendiente' : 'Sin datos'}</small>
      </li>;
    })}</ul>
  </div>;
}

export function SenalesSpot({ api }: { api: (ruta: string) => Promise<Respuesta> }) {
  const [datos, setDatos] = useState<Respuesta>();
  const [error, setError] = useState(false);
  const [lado, setLado] = useState<'ambas' | Lado>('ambas');
  const [minimo, setMinimo] = useState(0);
  const [busqueda, setBusqueda] = useState('');

  useEffect(() => {
    let vigente = true;
    let timer: number;
    async function actualizar() {
      try {
        const lectura = await api('senales-spot');
        if (vigente) { setDatos(lectura); setError(false); }
      } catch {
        if (vigente) { setDatos(undefined); setError(true); }
      } finally {
        if (vigente) timer = window.setTimeout(actualizar, 20000);
      }
    }
    void actualizar();
    return () => { vigente = false; window.clearTimeout(timer); };
  }, [api]);

  function puntaje(lectura: Lectura) {
    return lado === 'ambas' ? Math.max(contar(lectura.compra), contar(lectura.venta)) : contar(lectura[lado]);
  }

  const pares = datos?.pares.filter(lectura => lectura.simbolo.includes(busqueda.trim().toUpperCase())
    && puntaje(lectura) >= minimo)
    .sort((a, b) => puntaje(b) - puntaje(a) || a.simbolo.localeCompare(b.simbolo)) ?? [];

  return <section className="superficie radar">
    <h2>Señales Spot</h2>
    <p>Pares del radar de MEXC · velas cerradas de 1 minuto</p>
    <p className="marca-tiempo">Las reglas se recalculan en cada vela. Una señal requiere 4 de 4 condiciones en la misma vela.</p>
    <div className="filtros-spot">
      <label>Buscar par
        <input type="search" placeholder="AAPL, BTC…" value={busqueda} onChange={e => setBusqueda(e.target.value)} />
      </label>
      <label>Priorizar
        <select value={lado} onChange={e => setLado(e.target.value as typeof lado)}>
          <option value="ambas">Compra y venta</option>
          <option value="compra">Compra</option>
          <option value="venta">Venta / salida</option>
        </select>
      </label>
      <label>Mínimo de condiciones
        <select value={minimo} onChange={e => setMinimo(Number(e.target.value))}>
          <option value={0}>Todos los pares</option>
          {[1, 2, 3, 4].map(n => <option key={n} value={n}>{n} de 4</option>)}
        </select>
      </label>
    </div>
    <p className="marca-tiempo" role="status">{error ? 'No se pudo actualizar. Reintentando…' : datos
      ? pares.length + ' de ' + datos.pares.length + ' pares · Última consulta ' + hora.format(datos.observado_ms)
      : 'Consultando velas de MEXC…'}</p>
    {datos && pares.length === 0 && <p className="vacio">Ningún par cumple el filtro en las velas consultadas.</p>}
    <div className="tarjetas-spot">
      {pares.map(lectura => <article className="tarjeta-spot" key={lectura.simbolo}>
        <div className="radar-cabecera">
          <h3>{lectura.simbolo}</h3>
          <strong className={lectura.senal === 'COMPRA' ? 'sube' : lectura.senal === 'VENTA' ? 'baja' : 'etiqueta-spot'}>
            {{ COMPRA: 'Señal de compra', VENTA: 'Señal de salida', 'SIN SEÑAL': 'Sin señal', 'SIN DATOS': 'Sin datos completos' }[lectura.senal]}
          </strong>
        </div>
        <p>{lectura.vela !== undefined ? 'Cierre ' + hora.format((lectura.vela + 60) * 1000) + ' · ' : ''}{lectura.estado}</p>
        <div className="columnas-spot">
          <Reglas lado="compra" lectura={lectura} />
          <Reglas lado="venta" lectura={lectura} />
        </div>
      </article>)}
    </div>
  </section>;
}
