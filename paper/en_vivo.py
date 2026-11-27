"""Paper local con datos actuales de BTCUSDT y una referencia SMA20."""

from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import json
import math
import sqlite3
from threading import Lock
import time

from paper.mercado import consulta
from paper.motor import MAX_CAIDA, cartera_inicial, ejecutar, marcar

DIA_MS = 86_400_000
SIMBOLO = "BTCUSDT"
INICIO = date(2026, 11, 26)
FIN = INICIO + timedelta(days=89)
DESLIZAMIENTO = Decimal("0.0005")


def observar():
    filas = consulta("klines", {"symbol": SIMBOLO, "interval": "1d", "limit": 22})
    hoy = time.time_ns() // 1_000_000 // DIA_MS * DIA_MS
    cerradas = [(f[0], float(f[4])) for f in filas if f[0] < hoy]
    ultimas = cerradas[-20:]
    esperadas = list(range(hoy - 20 * DIA_MS, hoy, DIA_MS))
    if [t for t, _ in ultimas] != esperadas or not all(math.isfinite(c) and c > 0 for _, c in ultimas):
        raise ValueError("Velas cerradas insuficientes, desordenadas o atrasadas")
    cierre = ultimas[-1][1]
    sma = math.fsum(c for _, c in ultimas) / len(ultimas)
    libro = consulta("ticker/bookTicker", {"symbol": SIMBOLO})
    instante = time.time_ns() // 1_000_000
    bid, ask = (Decimal(libro[k]) for k in ("bidPrice", "askPrice"))
    if (instante // DIA_MS * DIA_MS != hoy or libro.get("symbol") != SIMBOLO
            or not all(p.is_finite() for p in (bid, ask)) or not 0 < bid <= ask):
        raise ValueError("Libro inválido o cambio de sesión")
    return dict(sesion=datetime.fromtimestamp((hoy - DIA_MS) / 1000, timezone.utc).date().isoformat(),
                observado_utc=datetime.fromtimestamp(instante / 1000, timezone.utc).isoformat(),
                cierre=cierre, sma20=sma, bid=str(bid), ask=str(ask))


class PaperVivo:
    def __init__(self, ruta):
        self.ruta = ruta
        self.ciclo = Lock()
        with closing(self.conectar()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS estado (
                    id INTEGER PRIMARY KEY CHECK (id=1), modo TEXT NOT NULL,
                    version INTEGER NOT NULL, cartera TEXT NOT NULL, error TEXT
                );
                CREATE TABLE IF NOT EXISTS referencia (
                    id INTEGER PRIMARY KEY CHECK (id=1), cartera TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS decisiones (
                    sesion TEXT PRIMARY KEY, evidencia TEXT NOT NULL
                );
            """)
            db.execute("INSERT OR IGNORE INTO estado VALUES (1,'pausado',0,?,NULL)",
                       (json.dumps(cartera_inicial()),))
            db.execute("INSERT OR IGNORE INTO referencia VALUES (1,?)", (json.dumps(cartera_inicial()),))
            db.execute("UPDATE estado SET modo='pausado',version=version+1 WHERE modo='activo'")

    def conectar(self):
        db = sqlite3.connect(self.ruta, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    @staticmethod
    def estado_db(db):
        return db.execute("SELECT * FROM estado WHERE id=1").fetchone()

    def estado(self):
        with closing(self.conectar()) as db, db:
            db.execute("BEGIN")
            estado = self.estado_db(db)
            filas = db.execute("SELECT evidencia FROM decisiones ORDER BY sesion DESC")
            decisiones = [json.loads(f[0]) for f in filas]
            pasiva = json.loads(db.execute("SELECT cartera FROM referencia WHERE id=1").fetchone()[0])
            return dict(pasiva=pasiva, protocolo=dict(inicio=str(INICIO), fin=str(FIN),
                        esperadas=90, registradas=len(decisiones)), modo=estado["modo"], error=estado["error"], cartera=json.loads(estado["cartera"]),
                        decisiones=decisiones)

    def control(self, accion):
        modo = {"iniciar": "activo", "pausar": "pausado", "detener": "detenido"}[accion]
        with closing(self.conectar()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if self.estado_db(db)["modo"] in ("terminado", "incompleto"):
                return self.estado_db(db)["modo"]
            db.execute("UPDATE estado SET modo=?,version=version+1,error=NULL WHERE id=1", (modo,))
        return modo

    def avanzar(self, fuente=observar):
        if not self.ciclo.acquire(blocking=False):
            return False
        try:
            with closing(self.conectar()) as db, db:
                estado = self.estado_db(db)
                if estado["modo"] != "activo":
                    return False
                if fuente is observar:
                    ahora = datetime.now(timezone.utc)
                    objetivo = ahora.date() - timedelta(days=1)
                    if objetivo > FIN or (objetivo == FIN and ahora.hour >= 1):
                        db.execute("UPDATE estado SET modo='incompleto',error=? WHERE version=?",
                                   ("Faltó la observación final en la ventana fijada.", estado["version"]))
                        return False
                    if objetivo < INICIO or ahora.hour != 0 or ahora.minute < 5:
                        return False
                    if db.execute("SELECT 1 FROM decisiones WHERE sesion=?", (str(objetivo),)).fetchone():
                        return False
            try:
                dato = fuente()
            except (OSError, ValueError, ArithmeticError, TypeError, KeyError, IndexError):
                with closing(self.conectar()) as db, db:
                    db.execute("UPDATE estado SET error=? WHERE version=?",
                               ("Datos actuales de MEXC no disponibles.", estado["version"]))
                return False
            with closing(self.conectar()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                actual = self.estado_db(db)
                if actual["version"] != estado["version"]:
                    return False
                anterior = db.execute("SELECT MAX(sesion) FROM decisiones").fetchone()[0]
                if anterior is not None and dato["sesion"] <= anterior:
                    db.execute("UPDATE estado SET error=NULL WHERE id=1")
                    return False
                sesion = date.fromisoformat(dato["sesion"])
                if sesion < INICIO:
                    return False
                instante = datetime.fromisoformat(dato["observado_utc"]).astimezone(timezone.utc)
                if sesion > FIN or (sesion == FIN and instante.hour >= 1):
                    db.execute("UPDATE estado SET modo='incompleto',error=? WHERE id=1",
                               ("Faltó la observación de cierre del periodo en la ventana fijada.",))
                    return False
                if instante.hour != 0 or instante.minute < 5:
                    return False
                cartera = json.loads(actual["cartera"])
                pasiva = json.loads(db.execute("SELECT cartera FROM referencia WHERE id=1").fetchone()[0])
                bid, ask = Decimal(dato["bid"]), Decimal(dato["ask"])
                marcar(cartera, bid)
                cartera["riesgo_bloqueado"] |= cartera["caida"] >= MAX_CAIDA
                ultimo = sesion == FIN
                largo = not ultimo and dato["cierre"] > dato["sma20"] and not cartera["riesgo_bloqueado"]
                compra, venta = ask * (1 + DESLIZAMIENTO), bid * (1 - DESLIZAMIENTO)
                precio = compra if largo else venta
                accion = ejecutar(cartera, largo, precio)
                marcar(cartera, bid)
                marcar(pasiva, bid)
                accion_pasiva = ejecutar(pasiva, not ultimo, venta if ultimo else compra)
                marcar(pasiva, bid)
                dato.update(accion_pasiva=accion_pasiva, pasiva=pasiva, accion=accion, precio_simulado=str(precio) if accion in ("comprar", "vender") else None,
                            motivo=("Liquidación del periodo" if ultimo else "Límite de caída" if cartera["riesgo_bloqueado"] else
                                    "Cierre sobre SMA20" if largo else "Cierre igual o debajo de SMA20"),
                            cartera=cartera)
                db.execute("INSERT INTO decisiones VALUES (?,?)", (dato["sesion"], json.dumps(dato)))
                db.execute("UPDATE referencia SET cartera=? WHERE id=1", (json.dumps(pasiva),))
                conteo = db.execute("SELECT COUNT(*) FROM decisiones").fetchone()[0]
                modo = ("terminado" if conteo == 90 else "incompleto") if ultimo else "activo"
                db.execute("UPDATE estado SET cartera=?,modo=?,error=NULL WHERE id=1",
                           (json.dumps(cartera), modo))
            return True
        finally:
            self.ciclo.release()
