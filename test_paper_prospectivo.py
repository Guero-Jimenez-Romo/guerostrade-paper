from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from paper.auditar_prospectivo import auditar
from paper.en_vivo import FIN, INICIO, PaperVivo


def fuente(dia, hora=0):
    instante = datetime.combine(dia + timedelta(days=1), datetime.min.time(), timezone.utc)
    instante += timedelta(hours=hora, minutes=5)
    return lambda: dict(sesion=str(dia), observado_utc=instante.isoformat(),
                        cierre=110, sma20=100, bid="100", ask="101")


class PaperProspectivoTest(unittest.TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.ruta = Path(temporal.name) / "paper.sqlite"
        self.motor = PaperVivo(self.ruta)
        self.motor.control("iniciar")

    def test_auditoria_no_pausa_y_detecta_ventana_vencida(self):
        ahora = datetime.combine(INICIO + timedelta(days=1), datetime.min.time(), timezone.utc)
        pendiente = auditar(self.ruta, ahora + timedelta(minutes=59))
        self.assertEqual(pendiente["ventanas_vencidas_sin_registro"], [])
        vencida = auditar(self.ruta, ahora + timedelta(hours=1))
        self.assertEqual(vencida["ventanas_vencidas_sin_registro"], [str(INICIO)])
        self.assertEqual(self.motor.estado()["modo"], "activo")

    def test_reproduce_costo_y_deslizamiento_sin_duplicar(self):
        self.assertFalse(self.motor.avanzar(fuente(INICIO, hora=1)))
        self.assertTrue(self.motor.avanzar(fuente(INICIO)))
        self.assertFalse(self.motor.avanzar(fuente(INICIO)))
        self.assertEqual(self.motor.estado()["decisiones"][0]["precio_simulado"], "101.0505")
        resultado = auditar(self.ruta)
        self.assertEqual(resultado["cierres_registrados"], 1)
        self.assertEqual(resultado["retorno_sma20"], resultado["retorno_pasivo"])
        self.assertIsNone(resultado["cumple_criterios_de_revision"])

    def test_cierra_y_liquida_aun_si_faltan_sesiones(self):
        self.assertTrue(self.motor.avanzar(fuente(INICIO)))
        self.assertTrue(self.motor.avanzar(fuente(FIN)))
        estado = self.motor.estado()
        self.assertEqual(estado["modo"], "incompleto")
        self.assertEqual(estado["cartera"]["btc"], "0")
        self.assertEqual(estado["pasiva"]["btc"], "0")
        self.assertFalse(auditar(self.ruta)["cumple_criterios_de_revision"])
