"""Replay Paper con riesgo previo a la entrada, costos y bitácora verificable."""

from decimal import Decimal as D
from functools import lru_cache
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
from statistics import mean, stdev

from paper.motor import CAPITAL, COMISION, MINIMO_USDT, PASO_BTC, UMBRAL, leer_replay

BASE = Path(__file__).resolve().parents[1]
COSTO_PRECIO = D("0.0006")  # Medio spread de 1 pb + deslizamiento adverso de 5 pb.
RIESGO = D("0.01")
TOPE = D("0.25")
MAX_CAIDA = D("0.10")
PERDIDA_DIARIA = D("0.02")
MAX_RACHA = 3
MAX_SESIONES = 5
ORIGEN_HASH = "0" * 64


def huella(anterior, entrada):
    datos = json.dumps(entrada, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256((anterior + datos).encode()).hexdigest()


def verificar(ciclos):
    anterior = ORIGEN_HASH
    for ciclo in ciclos:
        cuerpo = {k: v for k, v in ciclo.items() if k != "sha256"}
        if ciclo["hash_anterior"] != anterior or ciclo["sha256"] != huella(anterior, cuerpo):
            return False
        anterior = ciclo["sha256"]
    return True


def planificar(precio, atr, efectivo, patrimonio):
    entrada = precio * (1 + COSTO_PRECIO)
    sl, tp = entrada - atr * D("1.5"), entrada + atr * D("3")
    if sl <= 0:
        return None
    costo_unitario = entrada * (1 + COMISION)
    ganancia = tp * (1 - COSTO_PRECIO) * (1 - COMISION) - costo_unitario
    perdida = costo_unitario - sl * (1 - COSTO_PRECIO) * (1 - COMISION)
    if ganancia < perdida:
        return None

    cantidad = min(patrimonio * RIESGO / perdida, patrimonio * TOPE / costo_unitario,
                   efectivo / costo_unitario) // PASO_BTC * PASO_BTC
    if cantidad * entrada < MINIMO_USDT:
        return None
    return {"entrada": entrada, "sl": sl, "tp": tp, "cantidad": cantidad, "rr": ganancia / perdida,
            "acierto_equilibrio": perdida / (ganancia + perdida), "riesgo_estimado": cantidad * perdida}


def salida_hora(vela, posicion):
    apertura, alto, bajo = map(D, vela[1:4])
    sl, tp = posicion["sl"], posicion["tp"]
    if apertura <= sl:
        return "Stop loss con brecha", apertura
    if apertura >= tp:
        return "Take profit", tp
    if bajo <= sl:
        return "Stop loss", sl
    if alto >= tp:
        return "Take profit", tp
    return None


def metricas(cierres, operaciones, costos):
    ventas = [D(o["pnl_neto"]) for o in operaciones if o["lado"] == "venta"]
    positivas = [p for p in ventas if p > 0]
    perdidas = -sum(p for p in ventas if p < 0)
    maximo, caida = CAPITAL, D(0)
    for patrimonio in cierres:
        maximo = max(maximo, patrimonio)
        caida = max(caida, 1 - patrimonio / maximo)

    retornos = [float(a / b - 1) for a, b in zip(cierres, [CAPITAL, *cierres])]
    volatilidad = stdev(retornos) if len(retornos) > 1 else 0
    n = len(ventas)
    acierto = len(positivas) / n if n else None
    intervalo = None
    if n:
        z2 = 1.96 ** 2
        centro = (acierto + z2 / (2 * n)) / (1 + z2 / n)
        margen = 1.96 * sqrt(acierto * (1 - acierto) / n + z2 / (4 * n * n)) / (1 + z2 / n)
        intervalo = [max(0, centro - margen), min(1, centro + margen)]
    return {"pnl": str(cierres[-1] - CAPITAL), "capital_final": str(cierres[-1]),
            "retorno": float(cierres[-1] / CAPITAL - 1), "drawdown": float(caida),
            "costos": str(costos), "entradas_y_salidas": len(operaciones), "cerradas": n,
            "win_rate": acierto, "wilson_95": intervalo, "expectativa": float(sum(ventas) / n) if n else None,
            "profit_factor": float(sum(positivas) / perdidas) if perdidas else None,
            "sharpe_diario": mean(retornos) / volatilidad * sqrt(365) if volatilidad else None}


def simular(filas, diarias, horarias):
    efectivo = maximo = CAPITAL
    costos, posicion, racha, bloqueado = D(0), None, 0, False
    ciclos, operaciones, cierres = [], [], []
    anterior = ORIGEN_HASH

    for i, fila in enumerate(filas):
        velas = horarias[i * 24:(i + 1) * 24]
        precio = D(velas[1][1])
        pronostico = fila["pronostico"]
        patrimonio_previo = cierres[-1] if cierres else CAPITAL
        historial = diarias[i:i + 20]
        rangos = [max(D(d[2]) - D(d[3]), abs(D(d[2]) - D(p[4])), abs(D(d[3]) - D(p[4])))
                  for p, d in zip(historial, historial[1:])]
        atr = mean(rangos[:14])
        for rango in rangos[14:]:
            atr = (atr * 13 + rango) / 14

        nuevas = []
        habia_posicion = posicion is not None
        def cerrar(motivo, referencia, instante):
            nonlocal efectivo, costos, posicion, racha, bloqueado
            salida = referencia * (1 - COSTO_PRECIO)
            bruto = salida * posicion["cantidad"]
            comision = bruto * COMISION
            pnl = bruto - comision - posicion["costo"]
            efectivo += bruto - comision
            costos += comision + (referencia - salida) * posicion["cantidad"]
            nuevas.append({"lado": "venta", "motivo": motivo, "fecha": fila["fecha"], "instante_ms": instante,
                           "precio": str(salida), "cantidad": str(posicion["cantidad"]), "comision": str(comision),
                           "costo_precio": str((referencia - salida) * posicion["cantidad"]), "pnl_neto": str(pnl),
                           "entrada_ms": posicion["instante_ms"]})
            racha = racha + 1 if pnl < 0 else 0
            bloqueado |= racha >= MAX_RACHA
            posicion = None

        # Una posición existente ya estaba expuesta durante la primera hora UTC.
        primera = salida_hora(velas[0], posicion) if posicion else None
        if primera:
            cerrar(*primera, velas[0][0])
        patrimonio = efectivo + (posicion["cantidad"] * precio if posicion else 0)
        bloqueado |= 1 - patrimonio / maximo >= MAX_CAIDA or racha >= MAX_RACHA
        riesgo_diario = 1 - patrimonio / patrimonio_previo >= PERDIDA_DIARIA
        if posicion and (bloqueado or riesgo_diario or pronostico <= UMBRAL or i - posicion["dia"] >= MAX_SESIONES):
            motivo = ("Límite de riesgo" if bloqueado or riesgo_diario else
                      "Salida por señal" if pronostico <= UMBRAL else "Tiempo máximo")
            cerrar(motivo, precio, velas[1][0])

        plan = None
        if habia_posicion:
            motivo = "Posición gestionada"
        elif bloqueado or riesgo_diario:
            motivo = "Veto de riesgo"
        elif i == len(filas) - 1:
            motivo = "Cierre del periodo"
        elif pronostico <= UMBRAL:
            motivo = "Pronóstico bajo el umbral"
        else:
            plan = planificar(precio, atr, efectivo, patrimonio)
            motivo = "Entrada long" if plan else "Veto por tamaño o RR neto"
        if plan:
            bruto = plan["entrada"] * plan["cantidad"]
            comision = bruto * COMISION
            costo_precio = (plan["entrada"] - precio) * plan["cantidad"]
            posicion = {**plan, "costo": bruto + comision, "dia": i, "instante_ms": velas[1][0]}
            efectivo -= posicion["costo"]
            costos += comision + costo_precio
            nuevas.append({"lado": "compra", "motivo": motivo, "fecha": fila["fecha"], "instante_ms": velas[1][0],
                           "precio": str(plan["entrada"]), "cantidad": str(plan["cantidad"]), "comision": str(comision),
                           "costo_precio": str(costo_precio), "pnl_neto": None,
                           "plan": {k: str(v) for k, v in plan.items()}})
        if posicion:
            for vela in velas[1:]:
                salida = salida_hora(vela, posicion)
                if salida:
                    cerrar(*salida, vela[0])
                    break
        if posicion and (i == len(filas) - 1 or i - posicion["dia"] + 1 >= MAX_SESIONES):
            cerrar("Fin del periodo" if i == len(filas) - 1 else "Tiempo máximo",
                   D(velas[-1][4]), velas[-1][0] + 3_600_000)

        patrimonio_final = efectivo + (posicion["cantidad"] * D(velas[-1][4]) if posicion else 0)
        maximo = max(maximo, patrimonio_final)
        bloqueado |= 1 - patrimonio_final / maximo >= MAX_CAIDA
        cierres.append(patrimonio_final)
        operaciones.extend(nuevas)
        ciclo = {"fecha": fila["fecha"], "senal": pronostico > UMBRAL, "pronostico": pronostico,
                 "emision_utc": fila["emision_utc"], "ejecucion_utc": fila["ejecucion_utc"],
                 "motivo": motivo, "atr": str(atr), "precio_referencia": str(precio), "hash_anterior": anterior,
                 "operaciones": nuevas, "patrimonio": str(patrimonio_final), "bloqueado": bloqueado,
                 "riesgo_diario": riesgo_diario}
        anterior = ciclo["sha256"] = huella(anterior, ciclo)
        ciclos.append(ciclo)
    return {"fuente": "MEXC Spot BTCUSDT", "modo": "replay histórico",
            "metricas": metricas(cierres, operaciones, costos), "ciclos": ciclos, "sha256_final": anterior}


@lru_cache(maxsize=1)
def resultado_demo():
    replay, _ = leer_replay(BASE / "work/ml/paper-btc-replay-va.json")
    velas = json.loads((BASE / "work/ml/velas-replay-btc.json").read_text())
    return simular(replay, velas["diarias"], velas["horarias"])
