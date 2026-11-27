import { useEffect, useRef, useState } from 'react';

export type Barra = { ts: number; open: number; high: number; low: number; close: number; volume: number };
const precio = new Intl.NumberFormat('es-MX', { maximumFractionDigits: 0 });

export function VelasBtc({ api }: { api: (ruta: string) => Promise<unknown> }) {
  const [barras, setBarras] = useState<Barra[]>();
  const [error, setError] = useState(false);
  const lienzo = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    let vigente = true;
    let timer: number;
    async function actualizar() {
      try {
        const datos = await api('velas-btc') as Barra[];
        if (vigente) { setBarras(datos); setError(false); }
      } catch {
        if (vigente) setError(true);
      } finally {
        if (vigente) timer = window.setTimeout(actualizar, 60000);
      }
    }
    void actualizar();
    return () => { vigente = false; window.clearTimeout(timer); };
  }, [api]);

  useEffect(() => {
    const canvas = lienzo.current;
    if (!canvas || !barras?.length) return;
    const pintar = () => {
      const { clientWidth: w, clientHeight: h } = canvas;
      if (w < 88 || h === 0) return;
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      const ctx = canvas.getContext('2d');
      if (!ctx) return;
      ctx.scale(dpr, dpr);
      const visibles = barras.slice(-(w < 500 ? 28 : 50));
      const minimo = Math.min(...visibles.map(v => v.low));
      const maximo = Math.max(...visibles.map(v => v.high), minimo + 1);
      const espaciamiento = (w - 70) / visibles.length;
      const x = (i: number) => 62 + espaciamiento * (i + .5);
      const y = (v: number) => 12 + (maximo - v) / (maximo - minimo) * (h - 35);
      ctx.font = '12px system-ui';
      for (let i = 0; i <= 4; i++) {
        const v = minimo + (maximo - minimo) * i / 4;
        ctx.fillStyle = '#c1b1d9'; ctx.fillText(precio.format(v), 2, y(v) + 4);
        ctx.strokeStyle = '#483a5c'; ctx.beginPath(); ctx.moveTo(58, y(v)); ctx.lineTo(w - 6, y(v)); ctx.stroke();
      }
      visibles.forEach((v, i) => {
        const cx = x(i);
        ctx.strokeStyle = ctx.fillStyle = v.close >= v.open ? '#76dfcb' : '#ffacac';
        ctx.beginPath(); ctx.moveTo(cx, y(v.high)); ctx.lineTo(cx, y(v.low)); ctx.stroke();
        const ancho = Math.max(2, espaciamiento * .61);
        ctx.fillRect(cx - ancho / 2, y(Math.max(v.open, v.close)), ancho, Math.max(1, Math.abs(y(v.close) - y(v.open))));
      });
      ctx.strokeStyle = '#dcb1ff'; ctx.lineWidth = 1.6; ctx.beginPath();
      let previo = false;
      visibles.forEach((v, i) => {
        const fin = barras.length - visibles.length + i;
        const ventana = barras.slice(Math.max(0, fin - 19), fin + 1);
        if (ventana.length < 20 || v.ts - ventana[0].ts !== 19 * 3600) { previo = false; return; }
        const promedio = ventana.reduce((total, b) => total + b.close, 0) / 20;
        if (previo) ctx.lineTo(x(i), y(promedio));
        else ctx.moveTo(x(i), y(promedio));
        previo = true;
      });
      ctx.stroke();
    };
    const resize = new ResizeObserver(pintar);
    resize.observe(canvas);
    pintar();
    return () => resize.disconnect();
  }, [barras]);

  return <section className="velas-btc">
    <h3>BTC/USDT · Velas de 1 hora</h3>
    <p className="marca-tiempo">{error ? 'Sin actualización de MEXC' + (barras?.length ? ' · gráfico anterior' : '')
      : barras ? 'Velas cerradas · SMA20 en violeta' : 'Consultando velas…'}</p>
    {!!barras?.length && <canvas ref={lienzo} role="img" aria-label="Velas horarias cerradas de BTC/USDT con media móvil de 20 horas" />}
  </section>;
}
