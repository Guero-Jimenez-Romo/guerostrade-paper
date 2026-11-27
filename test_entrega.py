from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from paper.demo import CAPITAL, RIESGO, planificar, resultado_demo, salida_hora, verificar
from paper.mercado import consulta
from paper.motor import Motor, validar_propuesta
from paper.servidor import crear_app


class EntregaPaperTest(TestCase):
    def test_el_transporte_y_el_gateway_bloquean_ejecucion_real(self):
        with patch("paper.mercado.build_opener") as transporte:
            with self.assertRaises(PermissionError):
                consulta("order", {"symbol": "BTCUSDT"})
            transporte.assert_not_called()
        with TemporaryDirectory() as carpeta:
            motor = Motor(Path(carpeta) / "replay.sqlite", "work/ml/paper-btc-replay-va.json")
            with patch.dict("os.environ", {"GUEROSTRADE_MODO": "real"}):
                with self.assertRaises(ValueError):
                    crear_app(motor, "local")
            cliente = crear_app(motor, "local").test_client()
            self.assertEqual(cliente.post("/api/orden-real", json={}).status_code, 403)
            self.assertEqual(cliente.post("/api/v3/order", json={}).status_code, 403)
            self.assertEqual(cliente.get("/api/demo").status_code, 401)
            cliente.post("/api/sesion", json={"clave": "local"})
            self.assertEqual(len(cliente.get("/api/demo").json["ciclos"]), 24)

    def test_stop_prioritario_y_tamano_neto(self):
        plan = planificar(Decimal("80000"), Decimal("3500"), CAPITAL, CAPITAL)
        self.assertGreater(plan["tp"], plan["entrada"])
        self.assertGreater(plan["entrada"], plan["sl"])
        self.assertGreaterEqual(plan["rr"], 1)
        self.assertLessEqual(plan["riesgo_estimado"], CAPITAL * RIESGO)
        vela = [0, str(plan["entrada"]), str(plan["tp"] + 1), str(plan["sl"] - 1)]
        self.assertEqual(salida_hora(vela, plan), ("Stop loss", plan["sl"]))
        vela[1] = str(plan["sl"] - 2)
        self.assertEqual(salida_hora(vela, plan)[1], plan["sl"] - 2)

    def test_ollama_no_puede_agregar_una_orden_a_su_respuesta(self):
        propuesta = {"aprobar": True, "confianza": .8, "razon": "El pronóstico supera el umbral."}
        self.assertEqual(validar_propuesta(propuesta), (True, .8, propuesta["razon"]))
        with self.assertRaises(ValueError):
            validar_propuesta({**propuesta, "orden": "comprar"})
        with self.assertRaises(ValueError):
            validar_propuesta({**propuesta, "confianza": 2})

    def test_bitacora_es_reproducible_y_detecta_cambios(self):
        resultado = resultado_demo()
        self.assertTrue(verificar(resultado["ciclos"]))
        self.assertEqual(resultado["metricas"]["cerradas"], 5)
        self.assertEqual(round(Decimal(resultado["metricas"]["pnl"]), 2), Decimal("738.22"))
        alterado = deepcopy(resultado["ciclos"])
        alterado[0]["motivo"] = "Registro alterado"
        self.assertFalse(verificar(alterado))
