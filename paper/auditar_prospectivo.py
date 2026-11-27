"""Verifica la bitácora de BTCUSDT Paper sin cambiar el estado de la corrida."""

import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import sqlite3

from paper.en_vivo import DESLIZAMIENTO, FIN, INICIO
from paper.motor import CAPITAL, MAX_CAIDA, cartera_inicial, ejecutar, marcar


def auditar(ruta, ahora=None):
    ahora = ahora or datetime.now(timezone.utc)
    with closing(sqlite3.connect(ruta.resolve().as_uri() + "?mode=ro", uri=True)) as db, db:
        db.execute("BEGIN")
        modo, cartera_db = db.execute("SELECT modo,cartera FROM estado WHERE id=1").fetchone()
        pasiva_db = db.execute("SELECT cartera FROM referencia WHERE id=1").fetchone()[0]
        registros = list(db.execute("SELECT sesion,evidencia FROM decisiones ORDER BY sesion"))

    esperadas = [INICIO + timedelta(days=i) for i in range((FIN - INICIO).days + 1)]
    ventanas = {
        str(dia): datetime.combine(dia + timedelta(days=1), datetime.min.time(), timezone.utc)
        for dia in esperadas
    }
    cartera, pasiva = cartera_inicial(), cartera_inicial()
    for fecha, evidencia in registros:
        fila = json.loads(evidencia)
        hora = datetime.fromisoformat(fila["observado_utc"])
        inicio = ventanas.get(fecha)
        if (fila["sesion"] != fecha or inicio is None or
                not inicio + timedelta(minutes=5) <= hora < inicio + timedelta(hours=1)):
            raise ValueError(f"Registro fuera de protocolo: {fecha}")
        bid, ask = Decimal(fila["bid"]), Decimal(fila["ask"])
        if not (bid.is_finite() and ask.is_finite() and 0 < bid <= ask):
            raise ValueError(f"Cotización inválida: {fecha}")
        marcar(cartera, bid)
        marcar(pasiva, bid)
        cartera["riesgo_bloqueado"] |= cartera["caida"] >= MAX_CAIDA
        ultimo = fecha == str(FIN)
        largo = not ultimo and fila["cierre"] > fila["sma20"] and not cartera["riesgo_bloqueado"]
        compra, venta = ask * (1 + DESLIZAMIENTO), bid * (1 - DESLIZAMIENTO)
        precio = compra if largo else venta
        accion = ejecutar(cartera, largo, precio)
        accion_pasiva = ejecutar(pasiva, not ultimo, venta if ultimo else compra)
        marcar(cartera, bid)
        marcar(pasiva, bid)
        precio_registrado = str(precio) if accion in ("comprar", "vender") else None
        if (cartera != fila["cartera"] or pasiva != fila["pasiva"] or accion != fila["accion"]
                or accion_pasiva != fila["accion_pasiva"] or precio_registrado != fila["precio_simulado"]):
            raise ValueError(f"Las operaciones o saldos no se reproducen: {fecha}")

    if cartera != json.loads(cartera_db) or pasiva != json.loads(pasiva_db):
        raise ValueError("Los saldos guardados no coinciden con las decisiones")
    presentes = {fecha for fecha, _ in registros}
    faltantes = [fecha for fecha, inicio in ventanas.items()
                 if fecha not in presentes and ahora >= inicio + timedelta(hours=1)]
    retorno = Decimal(cartera["patrimonio"]) / CAPITAL - 1
    retorno_pasivo = Decimal(pasiva["patrimonio"]) / CAPITAL - 1
    revisable = None
    if modo in ("terminado", "incompleto"):
        revisable = (modo == "terminado" and len(presentes) == len(esperadas)
                     and retorno > 0 and retorno > retorno_pasivo and cartera["caida_maxima"] <= MAX_CAIDA)
    return dict(modo=modo, desde=str(INICIO), hasta=str(FIN), cierres_registrados=len(presentes),
                cierres_esperados=len(esperadas), ventanas_vencidas_sin_registro=faltantes,
                retorno_sma20=float(retorno), retorno_pasivo=float(retorno_pasivo),
                retorno_efectivo=0, caida_maxima_sma20=cartera["caida_maxima"],
                cumple_criterios_de_revision=revisable)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bitacora", type=Path)
    args = parser.parse_args()
    print(json.dumps(auditar(args.bitacora), indent=2, ensure_ascii=False))
