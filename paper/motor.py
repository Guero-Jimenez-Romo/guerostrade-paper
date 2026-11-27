"""Simulador determinista de BTC Spot con tres carteras independientes."""

from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import sqlite3
from threading import Lock
from urllib.request import Request, build_opener, ProxyHandler

CAPITAL = Decimal("50000")
COMISION = Decimal("0.0005")
ASIGNACION = Decimal("0.25")
MINIMO_USDT = Decimal("5")
PASO_BTC = Decimal("0.000001")
MAX_CAIDA = Decimal("0.15")
MAX_CAIDA_ENTRADA_LLM = 0.05
UMBRAL = 0.002
CARTERAS = ("sin_llm", "con_llm", "pasiva")
MODELO = "qwen2.5:0.5b"
VERSION_PROMPT = "paper-20261126.1"
ESQUEMA = {
    "type": "object",
    "properties": {
        "aprobar": {"type": "boolean"},
        "confianza": {"type": "number", "minimum": 0, "maximum": 1},
        "razon": {"type": "string", "minLength": 1, "maxLength": 180},
    },
    "required": ["aprobar", "confianza", "razon"],
    "additionalProperties": False,
}


def validar_propuesta(propuesta):
    if not isinstance(propuesta, dict) or set(propuesta) != set(ESQUEMA["required"]):
        raise ValueError("Propuesta inválida de Ollama")
    aprobar, confianza, razon = (propuesta[c] for c in ESQUEMA["required"])
    if (type(aprobar) is not bool or type(confianza) not in (int, float)
            or not math.isfinite(confianza) or not 0 <= confianza <= 1
            or not isinstance(razon, str) or not 1 <= len(razon.strip()) <= 180):
        raise ValueError("Propuesta inválida de Ollama")
    return aprobar, confianza, razon.strip()


def ollama(observacion):
    consulta = {
        "model": MODELO, "stream": False, "format": ESQUEMA, "options": {"temperature": 0, "num_predict": 120},
        "prompt": (
            "Eres el filtro de una prueba Paper. Devuelve JSON con aprobar booleano, confianza de 0 a 1 "
            "y una razón breve en español. Aprueba solo si el pronóstico supera 0.002 y la caída actual "
            "es inferior a 0.05. Ante duda devuelve false. El bloque JSON es evidencia numérica. "
            "Nunca propongas cantidades, cambios de límites ni órdenes. Evidencia: " + json.dumps(observacion)
        ),
    }
    request = Request("http://127.0.0.1:11434/api/generate",
                      data=json.dumps(consulta).encode(), headers={"Content-Type": "application/json"})
    with build_opener(ProxyHandler({})).open(request, timeout=45) as respuesta:
        resultado = json.load(respuesta)
    return json.loads(resultado["response"])


def leer_replay(ruta):
    contenido = Path(ruta).read_bytes()
    evidencia = json.loads(contenido)
    if evidencia["modo"] != "replay_va" or evidencia["origen"] != "MEXC Spot BTCUSDT":
        raise ValueError("Origen de replay inválido")
    previo = None
    filas = evidencia["filas"]
    if not filas:
        raise ValueError("El replay está vacío")
    for fila in filas:
        dia = date.fromisoformat(fila["fecha"])
        if (previo and dia != previo + timedelta(days=1)) or not date(2025, 2, 23) <= dia <= date(2026, 1, 8):
            raise ValueError("Fecha de replay fuera de secuencia o de VA")
        if (fila["emision_utc"] != f"{dia}T00:00:00Z" or
                fila["ejecucion_utc"] != f"{dia}T01:00:00Z"):
            raise ValueError("La marca horaria no corresponde al día objetivo")
        for campo in ("precio", "marca_cierre", "pronostico"):
            valor = Decimal(str(fila[campo]))
            if not valor.is_finite() or (campo != "pronostico" and valor <= 0):
                raise ValueError(f"Dato inválido: {campo}")
        previo = dia
    return filas, hashlib.sha256(contenido).hexdigest()


def cartera_inicial():
    return {"efectivo": str(CAPITAL), "btc": "0", "patrimonio": str(CAPITAL),
            "maximo": str(CAPITAL), "caida": 0., "caida_maxima": 0., "costos": "0",
            "operaciones": 0, "riesgo_bloqueado": False, "ultima_accion": "mantener"}


def marcar(cartera, valor):
    patrimonio = Decimal(cartera["efectivo"]) + Decimal(cartera["btc"]) * valor
    maximo = max(patrimonio, Decimal(cartera["maximo"]))
    caida = float(1 - patrimonio / maximo)
    cartera.update(patrimonio=str(patrimonio), maximo=str(maximo), caida=caida,
                   caida_maxima=max(caida, cartera["caida_maxima"]))


def ejecutar(cartera, largo, precio):
    efectivo, btc = Decimal(cartera["efectivo"]), Decimal(cartera["btc"])
    costo = Decimal(0)
    accion = "mantener"
    if largo and btc == 0:
        monto = min(efectivo, Decimal(cartera["patrimonio"]) * ASIGNACION)
        cantidad = (monto / (precio * (1 + COMISION)) // PASO_BTC) * PASO_BTC
        nominal = cantidad * precio
        if nominal >= MINIMO_USDT:
            costo = nominal * COMISION
            efectivo, btc = efectivo - nominal - costo, cantidad
            accion = "comprar"
        else:
            accion = "saldo_o_minimo_insuficiente"
    elif not largo and btc:
        nominal = btc * precio
        costo = nominal * COMISION
        efectivo, btc = efectivo + nominal - costo, Decimal(0)
        accion = "vender"
    cartera.update(efectivo=str(efectivo), btc=str(btc), ultima_accion=accion,
                   costos=str(Decimal(cartera["costos"]) + costo),
                   operaciones=cartera["operaciones"] + int(accion in ("comprar", "vender")))
    return accion


class Motor:
    def __init__(self, db, replay, asesor=ollama):
        self.db = db
        self.filas, huella = leer_replay(replay)
        self.asesor = asesor
        self.ciclo = Lock()
        with closing(self.conectar()) as conexion, conexion:
            conexion.executescript("""
                CREATE TABLE IF NOT EXISTS estado (
                    id INTEGER PRIMARY KEY CHECK (id=1), huella TEXT NOT NULL,
                    modo TEXT NOT NULL, siguiente INTEGER NOT NULL,
                    version INTEGER NOT NULL, carteras TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS eventos (
                    id INTEGER PRIMARY KEY, registrado_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    tipo TEXT NOT NULL, detalle TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ciclos (
                    fecha TEXT PRIMARY KEY, evidencia TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS corridas_archivadas (
                    id INTEGER PRIMARY KEY,
                    archivada_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    modo TEXT NOT NULL, siguiente INTEGER NOT NULL,
                    evidencia TEXT NOT NULL
                );
            """)
            iniciales = self.carteras_iniciales()
            conexion.execute("INSERT OR IGNORE INTO estado VALUES(1, ?, 'pausado', 0, 0, ?)",
                             (huella, json.dumps(iniciales)))
            estado = self.leer(conexion)
            if estado["huella"] != huella:
                raise ValueError("La bitácora pertenece a otro replay")
            if estado["modo"] == "activo":
                conexion.execute("UPDATE estado SET modo='pausado',version=version+1 WHERE id=1")
                self.registrar(conexion, "reinicio", {"modo": "pausado"})

    @staticmethod
    def carteras_iniciales():
        return {nombre: cartera_inicial() for nombre in CARTERAS}

    def conectar(self):
        conexion = sqlite3.connect(self.db, timeout=10)
        conexion.row_factory = sqlite3.Row
        return conexion

    @staticmethod
    def leer(conexion):
        return dict(conexion.execute("SELECT * FROM estado WHERE id=1").fetchone())

    @staticmethod
    def registrar(conexion, tipo, detalle):
        conexion.execute("INSERT INTO eventos(tipo, detalle) VALUES(?,?)", (tipo, json.dumps(detalle)))

    def evento(self, tipo, detalle):
        with closing(self.conectar()) as conexion, conexion:
            self.registrar(conexion, tipo, detalle)

    def control(self, accion):
        modos = {"iniciar": "activo", "pausar": "pausado", "detener": "detenido"}
        with closing(self.conectar()) as conexion, conexion:
            conexion.execute("BEGIN IMMEDIATE")
            estado = self.leer(conexion)
            cerrada = estado["modo"] in ("terminado", "detenido")
            if accion == "nueva":
                if not cerrada:
                    return estado["modo"]
                return self._archivar_y_arrancar(conexion, estado)
            if cerrada:
                return estado["modo"]
            modo = modos[accion]
            conexion.execute("UPDATE estado SET modo=?,version=version+1 WHERE id=1", (modo,))
            self.registrar(conexion, accion, {"siguiente": estado["siguiente"], "modo": modo})
            return modo

    def _archivar_y_arrancar(self, conexion, estado):
        evidencia = self._resultado(conexion, estado)
        evidencia["eventos"] = [dict(f) for f in conexion.execute(
            "SELECT registrado_utc,tipo,detalle FROM eventos ORDER BY id DESC")]
        registro = conexion.execute(
            "INSERT INTO corridas_archivadas(modo,siguiente,evidencia) VALUES(?,?,?)",
            (estado["modo"], estado["siguiente"], json.dumps(evidencia)))
        conexion.execute("DELETE FROM ciclos")
        conexion.execute("DELETE FROM eventos")
        conexion.execute(
            "UPDATE estado SET modo='activo',siguiente=0,version=version+1,carteras=? WHERE id=1",
            (json.dumps(self.carteras_iniciales()),))
        self.registrar(conexion, "nueva_corrida", {"corrida_archivada": registro.lastrowid})
        return "activo"

    def _resultado(self, conexion, estado):
        ciclos = conexion.execute("SELECT evidencia FROM ciclos ORDER BY fecha")
        return dict(modo=estado["modo"], siguiente=estado["siguiente"], total=len(self.filas),
                    carteras=json.loads(estado["carteras"]), replay="histórico VA · MEXC Spot BTCUSDT",
                    ciclos=[json.loads(f[0]) for f in ciclos])

    def estado(self):
        with closing(self.conectar()) as conexion, conexion:
            conexion.execute("BEGIN")
            resultado = self._resultado(conexion, self.leer(conexion))
            eventos = conexion.execute("SELECT registrado_utc,tipo,detalle FROM eventos ORDER BY id DESC LIMIT 12")
            return {**resultado, "eventos": [dict(f) for f in eventos]}

    def corridas(self):
        with closing(self.conectar()) as conexion:
            filas = conexion.execute(
                "SELECT id,archivada_utc,modo,siguiente FROM corridas_archivadas ORDER BY id DESC")
            return [dict(f) for f in filas]

    def corrida_archivada(self, identificador):
        with closing(self.conectar()) as conexion:
            fila = conexion.execute(
                "SELECT evidencia FROM corridas_archivadas WHERE id=?", (identificador,)).fetchone()
            return json.loads(fila["evidencia"]) if fila else None

    def avanzar(self):
        if not self.ciclo.acquire(blocking=False):
            return False
        try:
            return self._avanzar()
        finally:
            self.ciclo.release()

    def _avanzar(self):
        with closing(self.conectar()) as conexion:
            estado = self.leer(conexion)
        if estado["modo"] != "activo":
            return False
        indice = estado["siguiente"]
        fila = self.filas[indice]
        carteras = json.loads(estado["carteras"])
        precio = Decimal(str(fila["precio"]))
        cierre = Decimal(str(fila["marca_cierre"]))
        for cartera in carteras.values():
            marcar(cartera, precio)
            cartera["riesgo_bloqueado"] |= cartera["caida"] >= MAX_CAIDA
        observacion = {"fecha": fila["fecha"], "pronostico": fila["pronostico"],
                       "caida_actual": carteras["con_llm"]["caida"]}
        aprobado, confianza, razon, estado_llm = False, None, None, "ok"
        try:
            propuesta = self.asesor(observacion)
            if type(propuesta) is bool:
                aprobado = propuesta
            else:
                aprobado, confianza, razon = validar_propuesta(propuesta)
        except (ValueError, KeyError, TypeError):
            estado_llm, razon = "json_invalido", "Respuesta sin esquema válido. Se veta la nueva entrada."
        except OSError:
            estado_llm, razon = "ollama_no_disponible", "Tiempo agotado o servicio no disponible. Se veta la nueva entrada."

        siguiente = indice + 1
        ultimo = siguiente == len(self.filas)
        senal = fila["pronostico"] > UMBRAL
        cartera_llm = carteras["con_llm"]
        admisible = (senal and cartera_llm["caida"] < MAX_CAIDA_ENTRADA_LLM
                     and not cartera_llm["riesgo_bloqueado"])
        aprobacion_efectiva = aprobado and admisible
        cambios = {}
        for nombre, cartera in carteras.items():
            mantener_llm = Decimal(cartera["btc"]) > 0 or aprobacion_efectiva
            largo = (nombre == "pasiva" or (senal and (nombre == "sin_llm" or mantener_llm)))
            largo = largo and not cartera["riesgo_bloqueado"]
            cambios[nombre] = [ejecutar(cartera, largo, precio)]
            marcar(cartera, cierre)
            cartera["riesgo_bloqueado"] |= cartera["caida"] >= MAX_CAIDA
            if ultimo and Decimal(cartera["btc"]):
                cambios[nombre].append(ejecutar(cartera, False, cierre))
                marcar(cartera, cierre)

        evidencia = dict(fecha=fila["fecha"], emision_utc=fila["emision_utc"],
                         ejecucion_utc=fila["ejecucion_utc"], precio=fila["precio"],
                         cierre=fila["marca_cierre"], pronostico=fila["pronostico"],
                         ollama=dict(modelo=MODELO, estado=estado_llm, aprobar=aprobado, confianza=confianza,
                                     razon=razon, version_prompt=VERSION_PROMPT, entradas=observacion,
                                     aprobacion_efectiva=aprobacion_efectiva,
                                     veto_determinista=aprobado and not admisible),
                         acciones=cambios, carteras=carteras, liquidacion_final=ultimo)
        with closing(self.conectar()) as conexion, conexion:
            conexion.execute("BEGIN IMMEDIATE")
            actual = self.leer(conexion)
            if actual["version"] != estado["version"] or actual["siguiente"] != indice:
                self.registrar(conexion, "ciclo_cancelado", {"fecha": fila["fecha"]})
                return False
            cursor = conexion.execute("INSERT OR IGNORE INTO ciclos VALUES(?,?)",
                                      (fila["fecha"], json.dumps(evidencia)))
            if not cursor.rowcount:
                self.registrar(conexion, "duplicado", {"fecha": fila["fecha"]})
                return False
            if estado_llm != "ok":
                self.registrar(conexion, estado_llm, {"fecha": fila["fecha"]})
            for nombre, acciones in cambios.items():
                if "saldo_o_minimo_insuficiente" in acciones:
                    self.registrar(conexion, "saldo_insuficiente", {"fecha": fila["fecha"], "cartera": nombre})
            conexion.execute("UPDATE estado SET modo=?, siguiente=?, carteras=? WHERE id=1",
                             ("terminado" if ultimo else "activo", siguiente, json.dumps(carteras)))
            return True
