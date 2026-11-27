"""Contraste descriptivo del replay de 24 días. No usa el periodo reservado."""

from decimal import Decimal as D
import json
from pathlib import Path
from random import Random
from statistics import median

from paper.demo import CAPITAL, COMISION, COSTO_PRECIO, PASO_BTC, UMBRAL, resultado_demo, simular


def main():
    replay = json.loads(Path("work/ml/paper-btc-replay-va.json").read_text())["filas"]
    velas = json.loads(Path("work/ml/velas-replay-btc.json").read_text())
    diarias, horas = velas["diarias"], velas["horarias"]

    compra = D(horas[1][1]) * (1 + COSTO_PRECIO)
    venta = D(horas[-1][4]) * (1 - COSTO_PRECIO)
    cantidad = CAPITAL / (compra * (1 + COMISION)) // PASO_BTC * PASO_BTC
    pasivo = cantidad * (venta * (1 - COMISION) - compra * (1 + COMISION)) / CAPITAL

    def retorno(indices):
        filas = [{**fila, "pronostico": float(i in indices)} for i, fila in enumerate(replay)]
        return simular(filas, diarias, horas)["metricas"]["retorno"]

    media = {i for i in range(len(replay)) if D(diarias[i + 19][4]) >
             sum(D(d[4]) for d in diarias[i:i + 20]) / 20}
    n = sum(f["pronostico"] > UMBRAL for f in replay)
    generador = Random(20261126)
    aleatorio = sorted(retorno(set(generador.sample(range(len(replay)), n))) for _ in range(500))
    modelo = resultado_demo()["metricas"]["retorno"]
    resultado = {"ventana": [replay[0]["fecha"], replay[-1]["fecha"]], "lstm": modelo,
                 "comprar_y_mantener": float(pasivo), "sma20": retorno(media),
                 "azar_500_mediana": median(aleatorio), "azar_500_p05": aleatorio[24],
                 "azar_500_p95": aleatorio[474], "fraccion_azar_igual_o_mejor": sum(x >= modelo for x in aleatorio) / len(aleatorio)}
    print(json.dumps(resultado, indent=2))


if __name__ == "__main__":
    main()
