"""Recupera el insumo histórico público del replay sin cambiar sus pronósticos."""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path

from paper.mercado import consulta

HORA = 3_600_000
DIAS_ATR = 20
SALIDA = Path("work/ml/velas-replay-btc.json")


def milisegundos(dia):
    return int(datetime.combine(dia, time(), timezone.utc).timestamp() * 1000)


def descargar(intervalo, inicio, fin, paso):
    filas = []
    for primero in range(inicio, fin, 400 * paso):
        ultimo = min(primero + 400 * paso, fin)
        datos = consulta("klines", dict(symbol="BTCUSDT", interval=intervalo, startTime=primero,
                                        endTime=ultimo - 1, limit=400))
        filas.extend(fila[:6] for fila in datos)
    if [fila[0] for fila in filas] != list(range(inicio, fin, paso)):
        raise ValueError("MEXC no devolvió todas las velas esperadas")
    return filas


def main():
    replay = json.loads(Path("work/ml/paper-btc-replay-va.json").read_text())["filas"]
    primera = date.fromisoformat(replay[0]["fecha"])
    ultima = date.fromisoformat(replay[-1]["fecha"])
    inicio, fin = milisegundos(primera), milisegundos(ultima + timedelta(days=1))
    diarias = descargar("1d", milisegundos(primera - timedelta(days=DIAS_ATR)), fin, 24 * HORA)
    horas = descargar("60m", inicio, fin, HORA)
    for i, fila in enumerate(replay):
        if Decimal(horas[i * 24 + 1][1]) != Decimal(str(fila["precio"])):
            raise ValueError("La apertura histórica de las 01:00 no coincide")
    SALIDA.write_text(json.dumps({"fuente": "MEXC Spot BTCUSDT /api/v3/klines", "diarias": diarias,
                                 "horarias": horas}, indent=1) + "\n")


if __name__ == "__main__":
    main()
