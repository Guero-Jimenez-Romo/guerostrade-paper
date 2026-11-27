import { useEffect, useRef, useState } from 'react';
import type { PointerEvent } from 'react';

const centros = [
  { x: -3.8, y: 0.10, z: 0.12, color: '#53e5ce' },
  { x: -1.30, y: 0.08, z: 0.25, color: '#bba0ff' },
  { x: 0.45, y: -0.15, z: -0.15, color: '#78b9ff' },
  { x: 2.06, y: -1.24, z: 0.34, color: '#f2abec' },
  { x: 3.78, y: 0.26, z: 0.06, color: '#ffca86' },
];

const miembros = Array.from({ length: 5 }, (_, i) => {
  const angulo = i / 5 * Math.PI * 2;
  return { x: -2.55, y: Math.cos(angulo) * 1.49, z: Math.sin(angulo) * 1.1, color: '#bba0ff' };
});

const nodos = [...centros, ...miembros];
const enlaces = [
  ...miembros.flatMap((_, i) => [[0, centros.length + i], [centros.length + i, 1]]),
  [1, 2], [2, 3], [3, 4], [2, 4],
];

type Punto = { x: number; y: number; z: number };
type Proyeccion = Punto & { escala: number };
type Etapa = { nombre: string; detalle: string };
type Props = { etapas: Etapa[]; etapa: number | null; seleccionar: (etapa: number | null) => void };
type Puntero = { x: number; y: number };
type Camara = { giro: number; inclinacion: number; zoom: number };

const camaraInicial: Camara = { giro: 0, inclinacion: .35, zoom: 1 };
const limitar = (valor: number, minimo: number, maximo: number) =>
  Math.min(maximo, Math.max(minimo, valor));
const distancia = (a: Puntero, b: Puntero) => Math.hypot(a.x - b.x, a.y - b.y);

const fichasLstm = miembros.map((_, i) => ({
  nombre: 'Red LSTM ' + (i + 1),
  detalle: 'Este nodo representa uno de los cinco modelos de 16 unidades. Procesa la misma secuencia de 20 retornos que los demás. Su pronóstico aporta una quinta parte del promedio.',
}));

function esfera(ctx: CanvasRenderingContext2D, x: number, y: number, radio: number, color: string) {
  const halo = ctx.createRadialGradient(x, y, radio / 2, x, y, radio * 2.9);
  halo.addColorStop(0, color + '69');
  halo.addColorStop(1, color + '00');
  ctx.fillStyle = halo;
  ctx.fillRect(x - radio * 3, y - radio * 3, radio * 6, radio * 6);

  const brillo = ctx.createRadialGradient(x - radio * .32, y - radio * .38, 0, x, y, radio * 1.12);
  brillo.addColorStop(0, '#fffaff');
  brillo.addColorStop(.43, color);
  brillo.addColorStop(1, '#271d4e');
  ctx.fillStyle = brillo;
  ctx.beginPath();
  ctx.arc(x, y, radio, 0, Math.PI * 2);
  ctx.fill();
}

export function RedCerebro({ etapas, etapa, seleccionar }: Props) {
  const [animada, setAnimada] = useState(() => !matchMedia('(prefers-reduced-motion: reduce)').matches);
  const lienzo = useRef<HTMLCanvasElement>(null);
  const tiempo = useRef(0);
  const marcadores = useRef<Proyeccion[]>([]);
  const camara = useRef({ ...camaraInicial });
  const repintar = useRef<() => void>(() => {});
  const punteros = useRef(new Map<number, Puntero>());
  const gesto = useRef({ origen: { x: 0, y: 0 }, arrastre: false });
  const ficha = etapa === null ? null : [...etapas, ...fichasLstm][etapa];

  function ajustarZoom(factor: number) {
    camara.current.zoom = limitar(camara.current.zoom * factor, .65, 2.4);
    repintar.current();
  }

  function iniciarGesto(evento: PointerEvent<HTMLCanvasElement>) {
    if (evento.button !== 0) return;
    const punto = { x: evento.clientX, y: evento.clientY };
    if (!punteros.current.size) gesto.current = { origen: punto, arrastre: false };
    else gesto.current.arrastre = true;
    punteros.current.set(evento.pointerId, punto);
    evento.currentTarget.setPointerCapture(evento.pointerId);
  }

  function moverGesto(evento: PointerEvent<HTMLCanvasElement>) {
    const activos = punteros.current;
    const previo = activos.get(evento.pointerId);
    if (!previo) return;

    const actual = { x: evento.clientX, y: evento.clientY };
    activos.set(evento.pointerId, actual);
    const otro = Array.from(activos.entries()).find(([id]) => id !== evento.pointerId)?.[1];
    if (otro) {
      ajustarZoom(distancia(actual, otro) / Math.max(1, distancia(previo, otro)));
      return;
    }

    if (!gesto.current.arrastre && distancia(actual, gesto.current.origen) < 6) return;
    gesto.current.arrastre = true;
    camara.current.giro -= (actual.x - previo.x) * .011;
    camara.current.inclinacion = limitar(camara.current.inclinacion + (actual.y - previo.y) * .009, -1.2, 1.2);
    repintar.current();
  }

  function terminarGesto(evento: PointerEvent<HTMLCanvasElement>) {
    if (!punteros.current.delete(evento.pointerId) || gesto.current.arrastre) return;

    const rect = evento.currentTarget.getBoundingClientRect();
    const punto = { x: evento.clientX - rect.left, y: evento.clientY - rect.top };
    let cercano = -1;
    let menor = Infinity;
    marcadores.current.forEach((nodo, i) => {
      const separacion = distancia(punto, nodo);
      const limite = i < centros.length ? 22 : 14;
      if (separacion <= limite && separacion < menor) {
        cercano = i;
        menor = separacion;
      }
    });
    if (cercano >= 0) seleccionar(cercano);
  }

  useEffect(() => {
    const canvas = lienzo.current;
    const ctx = canvas?.getContext('2d');
    if (!canvas || !ctx) return;

    const superficie = canvas;
    const pincel = ctx;
    let cuadro = 0;
    let anterior: number | undefined;

    function pintar() {
      const { clientWidth: ancho, clientHeight: alto } = superficie;
      if (!ancho || !alto) return;
      const densidad = Math.min(window.devicePixelRatio || 1, 2);
      const pixelesX = Math.round(ancho * densidad);
      const pixelesY = Math.round(alto * densidad);
      if (superficie.width !== pixelesX || superficie.height !== pixelesY) {
        superficie.width = pixelesX;
        superficie.height = pixelesY;
      }
      pincel.setTransform(densidad, 0, 0, densidad, 0, 0);
      pincel.clearRect(0, 0, ancho, alto);

      const t = tiempo.current;
      const giro = camara.current.giro + Math.sin(t * .44) * .34;
      const inclinacion = camara.current.inclinacion + Math.sin(t * .39) * .17;
      const unidad = Math.min(ancho / 9.9, alto / 4.8) * camara.current.zoom;

      function proyectar({ x, y, z }: Punto): Proyeccion {
        const lateral = x * Math.cos(giro) + z * Math.sin(giro);
        const fondo = z * Math.cos(giro) - x * Math.sin(giro);
        const vertical = y * Math.cos(inclinacion) - fondo * Math.sin(inclinacion);
        const profundidad = y * Math.sin(inclinacion) + fondo * Math.cos(inclinacion);
        const escala = 10 / (10 - profundidad);
        return {
          x: ancho / 2 + lateral * unidad * escala,
          y: alto * .43 + vertical * unidad * escala,
          z: profundidad,
          escala,
        };
      }

      // Rejilla de referencia en el plano inferior del espacio 3D.
      pincel.strokeStyle = '#8d79d21d';
      pincel.lineWidth = 1;
      for (let x = -5; x <= 5; x += 1) {
        const a = proyectar({ x, y: 1.88, z: -2.6 });
        const b = proyectar({ x, y: 1.88, z: 2.6 });
        pincel.beginPath();
        pincel.moveTo(a.x, a.y);
        pincel.lineTo(b.x, b.y);
        pincel.stroke();
      }
      for (let z = -2.5; z <= 2.5; z += .65) {
        const a = proyectar({ x: -5, y: 1.88, z });
        const b = proyectar({ x: 5, y: 1.88, z });
        pincel.beginPath();
        pincel.moveTo(a.x, a.y);
        pincel.lineTo(b.x, b.y);
        pincel.stroke();
      }

      const puntos = nodos.map((nodo, i) => proyectar({
        x: nodo.x + Math.sin(t * .69 + i) * .095,
        y: nodo.y + Math.sin(t * 1.14 + i * 1.56) * .18,
        z: nodo.z + Math.cos(t * .90 + i) * .19,
      }));
      marcadores.current = puntos;

      enlaces.forEach(([desde, hasta], i) => {
        const a = puntos[desde];
        const b = puntos[hasta];
        const color = nodos[hasta].color;
        const directo = desde === 2 && hasta === 4;
        const destacado = desde === etapa || hasta === etapa;
        pincel.strokeStyle = color + (destacado ? 'a0' : '53');
        pincel.lineWidth = destacado ? 1.55 : 1;
        pincel.setLineDash(directo ? [4, 6] : []);
        pincel.beginPath();
        pincel.moveTo(a.x, a.y);
        pincel.lineTo(b.x, b.y);
        pincel.stroke();
        pincel.setLineDash([]);

        const avance = (t * .44 + i * .163) % 1;
        const pulso = 1.4 + (destacado ? .9 : 0);
        pincel.fillStyle = color;
        pincel.beginPath();
        pincel.arc(a.x + (b.x - a.x) * avance, a.y + (b.y - a.y) * avance, pulso, 0, Math.PI * 2);
        pincel.fill();
      });

      puntos.map((punto, i) => ({ ...punto, i })).sort((a, b) => a.z - b.z).forEach(({ x, y, escala, i }) => {
        const radio = (i < centros.length ? 12 : 4.2) * escala * (ancho < 560 ? .77 : 1);
        const color = nodos[i].color;
        esfera(pincel, x, y, radio, color);
        if (i === etapa) {
          pincel.strokeStyle = color + 'a0';
          pincel.lineWidth = 1;
          pincel.beginPath();
          pincel.arc(x, y, radio + 6 + Math.sin(t * 2.2) * 2, 0, 2 * Math.PI);
          pincel.stroke();
        }
      });

      if (ancho >= 560) {
        pincel.textAlign = 'center';
        pincel.textBaseline = 'middle';
        etapas.forEach(({ nombre }, i) => {
          const { x, y } = puntos[i];
          if (x < 0 || x > ancho || y < 0 || y + 43 > alto) return;
          const textoY = y + 33;
          pincel.font = i === etapa ? '600 12px system-ui' : '500 12px system-ui';
          const mitad = pincel.measureText(nombre).width / 2 + 8;
          const textoX = Math.max(mitad + 6, Math.min(x, ancho - mitad - 6));
          pincel.fillStyle = '#18122de8';
          pincel.beginPath();
          pincel.roundRect(textoX - mitad, textoY - 10, mitad * 2, 20, 5);
          pincel.fill();
          pincel.fillStyle = i === etapa ? '#ffffff' : '#d8cfee';
          pincel.fillText(nombre, textoX, textoY);
        });
      }
    }

    function mover(ahora: number) {
      if (anterior !== undefined) tiempo.current += Math.min((ahora - anterior) / 1000, .05) * .58;
      anterior = ahora;
      pintar();
      cuadro = requestAnimationFrame(mover);
    }

    function zoomRueda(evento: WheelEvent) {
      evento.preventDefault();
      const unidad = evento.deltaMode === 1 ? 16 : evento.deltaMode === 2 ? superficie.clientHeight : 1;
      const cambio = limitar(evento.deltaY * unidad, -240, 240);
      camara.current.zoom = limitar(camara.current.zoom * Math.exp(-cambio * .002), .65, 2.4);
      pintar();
    }

    repintar.current = pintar;
    superficie.addEventListener('wheel', zoomRueda, { passive: false });
    const observar = new ResizeObserver(pintar);
    observar.observe(superficie);
    pintar();
    if (animada) cuadro = requestAnimationFrame(mover);
    return () => {
      cancelAnimationFrame(cuadro);
      observar.disconnect();
      superficie.removeEventListener('wheel', zoomRueda);
    };
  }, [animada, etapa, etapas]);

  return <div className="red-cerebro">
    <div className="red-cerebro-cabecera">
      <span>Flujo de decisión</span>
      <div className="red-cerebro-controles" role="group" aria-label="Controles del mapa 3D">
        <button type="button" aria-label="Alejar" onClick={() => ajustarZoom(1 / 1.2)}>−</button>
        <button type="button" aria-label="Acercar" onClick={() => ajustarZoom(1.2)}>+</button>
        <button type="button" onClick={() => {
          camara.current = { ...camaraInicial };
          repintar.current();
        }}>Restablecer vista</button>
        <button type="button" onClick={() => setAnimada(valor => !valor)}>
          {animada ? 'Pausar animación' : 'Reanudar animación'}
        </button>
      </div>
    </div>
    <canvas ref={lienzo} role="img" aria-label="Mapa 3D de las etapas de la decisión"
      onPointerDown={iniciarGesto} onPointerMove={moverGesto} onPointerUp={terminarGesto}
      onLostPointerCapture={evento => punteros.current.delete(evento.pointerId)} />
    {ficha && <section className="detalle-cerebro ficha-cerebro" aria-label="Ficha del nodo">
      <div aria-live="polite">
        <h3>{ficha.nombre}</h3>
        <p>{ficha.detalle}</p>
      </div>
      <button type="button" onClick={() => seleccionar(null)}>Cerrar ficha</button>
    </section>}
    <p className="red-cerebro-leyenda"><span>5 redes LSTM</span><span>Ruta sin Ollama</span><span className="red-cerebro-ayuda">Arrastra para girar · Toca un nodo para ver su ficha</span></p>
  </div>;
}
