from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest

from paper.motor import Motor, cartera_inicial, ejecutar, leer_replay
from paper.servidor import crear_app


class PaperTest(unittest.TestCase):
    def setUp(self):
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.ruta = Path(temporal.name)
        self.replay = self.ruta / "replay.json"
        self.db = self.ruta / "estado.sqlite"
        self.filas = []
        for i, pronostico in enumerate((.01, -.01, .01)):
            dia = date(2025, 2, 23) + timedelta(days=i)
            self.filas.append(dict(fecha=str(dia), emision_utc=f"{dia}T00:00:00Z",
                                   ejecucion_utc=f"{dia}T01:00:00Z", precio=80000 + i,
                                   marca_cierre=80100 + i, pronostico=pronostico))
        self.escribir()

    def escribir(self):
        self.replay.write_text(json.dumps(dict(origen="MEXC Spot BTCUSDT", modo="replay_va", filas=self.filas)))

    def motor(self, asesor=lambda _: True):
        return Motor(self.db, self.replay, asesor)

    def test_autenticacion_y_control(self):
        motor = self.motor()
        cliente = crear_app(motor, "clave-local-de-prueba").test_client()
        self.assertEqual(cliente.get("/api/estado").status_code, 401)
        self.assertEqual(cliente.post("/api/sesion", json={"clave": "incorrecta"}).status_code, 401)
        self.assertEqual(cliente.post("/api/sesion", json={"clave": "clave-local-de-prueba"}).status_code, 200)
        self.assertEqual(cliente.post("/api/control/iniciar", data="x").status_code, 415)
        self.assertEqual(cliente.post("/api/control/iniciar", json={}).json["modo"], "activo")
        self.assertEqual(cliente.post("/api/control/detener", json={}).json["modo"], "detenido")
        self.assertFalse(motor.avanzar())
        self.assertEqual(motor.estado()["siguiente"], 0)

    def test_dato_atrasado_o_fuera_de_validacion(self):
        self.filas[1]["fecha"] = self.filas[0]["fecha"]
        self.escribir()
        with self.assertRaisesRegex(ValueError, "secuencia"):
            leer_replay(self.replay)

    def test_saldo_insuficiente(self):
        cartera = cartera_inicial()
        cartera["efectivo"] = "1"
        self.assertEqual(ejecutar(cartera, True, Decimal("80000")), "saldo_o_minimo_insuficiente")
        self.assertEqual(cartera["btc"], "0")

    def test_ollama_caido_y_json_invalido_se_registran_sin_entrada(self):
        def caido(_):
            raise ConnectionError("sin servicio")

        motor = self.motor(caido)
        motor.control("iniciar")
        self.assertTrue(motor.avanzar())
        motor.asesor = lambda _: "true"
        self.assertTrue(motor.avanzar())
        estado = motor.estado()
        self.assertEqual(estado["carteras"]["con_llm"]["btc"], "0")
        self.assertEqual(estado["ciclos"][0]["acciones"]["sin_llm"], ["comprar"])
        eventos = {e["tipo"] for e in estado["eventos"]}
        self.assertTrue({"ollama_no_disponible", "json_invalido"} <= eventos)

    def test_pausa_cancela_propuesta_que_llega_tarde_y_evita_ciclo_doble(self):
        entrada, liberar = Event(), Event()

        def lento(_):
            entrada.set()
            return liberar.wait(3)

        motor = self.motor(lento)
        motor.control("iniciar")
        hilo = Thread(target=motor.avanzar)
        hilo.start()
        try:
            self.assertTrue(entrada.wait(2))
            self.assertFalse(motor.avanzar())
            motor.control("pausar")
        finally:
            liberar.set()
            hilo.join(3)
        self.assertEqual(motor.estado()["siguiente"], 0)
        self.assertEqual(motor.estado()["ciclos"], [])

    def test_reinicio_pausa_y_continua_sin_duplicados(self):
        motor = self.motor()
        motor.control("iniciar")
        self.assertTrue(motor.avanzar())
        restablecido = self.motor()
        self.assertEqual(restablecido.estado()["modo"], "pausado")
        self.assertEqual(restablecido.estado()["siguiente"], 1)
        restablecido.control("iniciar")
        self.assertTrue(restablecido.avanzar())
        self.assertTrue(restablecido.avanzar())
        self.assertFalse(restablecido.avanzar())
        estado = restablecido.estado()
        self.assertEqual(estado["modo"], "terminado")
        self.assertEqual(len({c["fecha"] for c in estado["ciclos"]}), 3)
        self.assertTrue(all(c["btc"] == "0" for c in estado["carteras"].values()))

    def test_una_aprobacion_incompatible_con_el_umbral_se_veta(self):
        self.filas[0]["pronostico"] = -.01
        self.escribir()
        motor = self.motor(lambda _: {"aprobar": True, "confianza": 1, "razon": "Compra"})
        motor.control("iniciar")
        self.assertTrue(motor.avanzar())
        evidencia = motor.estado()["ciclos"][0]
        self.assertTrue(evidencia["ollama"]["aprobar"])
        self.assertFalse(evidencia["ollama"]["aprobacion_efectiva"])
        self.assertTrue(evidencia["ollama"]["veto_determinista"])
        self.assertEqual(evidencia["acciones"]["con_llm"], ["mantener"])

    def test_nueva_corrida_archiva_y_arranca_desde_cero(self):
        motor = self.motor()
        cliente = crear_app(motor, "clave-local-de-prueba").test_client()
        cliente.post("/api/sesion", json={"clave": "clave-local-de-prueba"})
        motor.control("iniciar")
        for _ in self.filas:
            self.assertTrue(motor.avanzar())
        anterior = motor.estado()
        self.assertEqual(anterior["modo"], "terminado")

        for _ in range(2):
            self.assertEqual(cliente.post("/api/control/nueva", json={}).json["modo"], "activo")
        nueva = motor.estado()
        self.assertEqual(nueva["siguiente"], 0)
        self.assertEqual(nueva["ciclos"], [])
        self.assertEqual(nueva["carteras"]["con_llm"], cartera_inicial())

        corridas = cliente.get("/api/corridas").json
        self.assertEqual(len(corridas), 1)
        guardada = cliente.get(f"/api/corridas/{corridas[0]['id']}").json
        self.assertEqual(guardada, anterior)
        self.assertTrue(motor.avanzar())
        self.assertEqual(motor.estado()["ciclos"][0]["fecha"], anterior["ciclos"][0]["fecha"])
        self.assertEqual(self.motor().corrida_archivada(corridas[0]["id"]), anterior)

    def test_fecha_ya_registrada_no_modifica_saldo(self):
        motor = self.motor()
        with closing(motor.conectar()) as conexion, conexion:
            conexion.execute("INSERT INTO ciclos VALUES(?,?)", (self.filas[0]["fecha"], "{}"))
        motor.control("iniciar")
        self.assertFalse(motor.avanzar())
        estado = motor.estado()
        self.assertEqual(estado["siguiente"], 0)
        self.assertEqual(estado["carteras"]["pasiva"]["efectivo"], "50000")
        self.assertEqual(estado["eventos"][0]["tipo"], "duplicado")
