"""Lecturas técnicas de los pares Spot del radar usando velas públicas cerradas."""

from concurrent.futures import ThreadPoolExecutor
from threading import Lock
import time

from condiciones import MAX_EDAD, analizar_velas
from paper.mercado import PARES, consulta
from velas_mexc import convertir_spot

CERROJO = Lock()
_CACHE = None


def consultar_par(simbolo):
    try:
        filas = consulta("klines", {"symbol": simbolo, "interval": "1m", "limit": 200})
        if not isinstance(filas, list):
            raise ValueError("Respuesta de velas inválida")
        ahora = time.time()
        barras = convertir_spot(filas, ahora)
        lectura = analizar_velas(barras, ahora, True, True, origen="mexc_1m")
    except (OSError, ValueError, TypeError):
        lectura = {"estado": "error de fuente", "senal": "SIN DATOS"}
    return {"simbolo": simbolo, **lectura}


def senales_spot():
    global _CACHE
    with CERROJO:
        if _CACHE is None or time.monotonic() - _CACHE[0] >= 20:
            with ThreadPoolExecutor(max_workers=3) as pool:
                pares = list(pool.map(consultar_par, PARES))
            _CACHE = time.monotonic(), time.time(), pares
        _, observado, pares = _CACHE

    ahora = time.time()
    vigentes = []
    for par in pares:
        vela = par.get("vela")
        if vela is not None and ahora - (vela + 60) > MAX_EDAD:
            par = {"simbolo": par["simbolo"], "vela": vela, "estado": "atrasado", "senal": "SIN DATOS"}
        vigentes.append(par)
    return {"observado_ms": int(observado * 1000), "pares": vigentes}
