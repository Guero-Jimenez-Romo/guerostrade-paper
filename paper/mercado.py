"""Consultas Spot de solo lectura para el panel local."""

from decimal import Decimal, InvalidOperation
import json
import time
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

API = "https://api.mexc.com/api/v3/"
PARES = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "AAPLXUSDT", "METAXUSDT", "MSFTONUSDT")


class SinRedireccion(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


RUTAS_PUBLICAS = {"klines", "ticker/bookTicker"}


def consulta(ruta, parametros=None):
    if ruta not in RUTAS_PUBLICAS:
        raise PermissionError("El transporte de MEXC solo admite datos públicos")
    query = urlencode(parametros or {})
    solicitud = Request(API + ruta + ("?" + query if query else ""), method="GET")
    with build_opener(ProxyHandler({}), SinRedireccion()).open(solicitud, timeout=8) as respuesta:
        return json.load(respuesta)


def radar():
    libros = consulta("ticker/bookTicker")
    if not isinstance(libros, list):
        raise ValueError("Respuesta de cotizaciones inválida")
    activos = {}
    for fila in libros:
        simbolo = fila.get("symbol")
        if simbolo not in PARES:
            continue
        try:
            bid, ask = (Decimal(fila[k]) for k in ("bidPrice", "askPrice"))
            if not all(x.is_finite() for x in (bid, ask)) or not 0 < bid <= ask:
                continue
            medio = (bid + ask) / 2
            activos[simbolo] = dict(bid=str(bid), ask=str(ask), medio=str(medio),
                                    spread_pb=float((ask - bid) / medio * 10000))
        except (InvalidOperation, KeyError, ValueError, TypeError):
            continue
    return dict(observado_ms=time.time_ns() // 1_000_000,
                pares=[dict(simbolo=s, cotizacion=activos.get(s)) for s in PARES])


def velas_btc():
    from velas_mexc import convertir_spot

    ahora = time.time()
    filas = consulta("klines", {"symbol": "BTCUSDT", "interval": "60m", "limit": 72})
    # El conversor común filtra velas de un minuto; aquí se exige el cierre de la hora.
    if not isinstance(filas, list):
        raise ValueError("Velas de BTC/USDT no disponibles")
    cerradas = [fila for fila in filas if len(fila) >= 7 and int(fila[0]) + 3_600_000 <= ahora * 1000]
    barras = convertir_spot(cerradas, ahora)
    return [{"ts": t, **{campo: barra[campo] for campo in ("open", "high", "low", "close", "volume")}}
            for t, barra in sorted(barras.items())]
