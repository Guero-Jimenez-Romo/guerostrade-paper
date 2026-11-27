"""Panel local y gateway autenticado del replay Paper."""

import argparse
import fcntl
from functools import wraps
import hmac
import logging
import os
from pathlib import Path
import secrets
from threading import Event, Thread

from flask import Flask, jsonify, request, send_from_directory, session
from werkzeug.serving import make_server

from paper.motor import Motor
from paper.demo import resultado_demo
from paper.en_vivo import PaperVivo
from paper.mercado import radar, velas_btc
from paper.senales_spot import senales_spot

BASE = Path(__file__).resolve().parent.parent
UI = BASE / "paper/ui/dist"


def crear_app(motor, clave, vivo=None):
    if os.environ.get("GUEROSTRADE_MODO", "paper") != "paper":
        raise ValueError("GuerosTrade solo admite ejecución Paper")
    app = Flask(__name__, static_folder=UI / "assets", static_url_path="/assets")
    app.config.update(SECRET_KEY=secrets.token_hex(32), SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE="Strict", TRUSTED_HOSTS=["localhost", "127.0.0.1"],
                      MAX_CONTENT_LENGTH=4096)

    @app.after_request
    def cabeceras(respuesta):
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        respuesta.headers["Cache-Control"] = "no-store"
        respuesta.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        return respuesta

    def autenticado(fn):
        @wraps(fn)
        def vista(*args, **kwargs):
            autorizado = session.get("autenticado")
            cabecera = request.headers.get("Authorization", "")
            token = "Bearer " + clave
            if not autorizado and not hmac.compare_digest(cabecera.encode(), token.encode()):
                motor.evento("clave_incorrecta", {"ruta": request.path})
                return jsonify(error="Acceso privado"), 401
            if request.method == "POST" and autorizado and not request.is_json:
                return jsonify(error="Se requiere JSON"), 415
            return fn(*args, **kwargs)
        return vista

    @app.get("/")
    def inicio():
        return send_from_directory(UI, "index.html")

    @app.post("/api/sesion")
    def ingresar():
        datos = request.get_json(silent=True)
        candidata = datos.get("clave") if isinstance(datos, dict) else None
        if not isinstance(candidata, str) or not hmac.compare_digest(candidata.encode(), clave.encode()):
            motor.evento("clave_incorrecta", {"ruta": request.path})
            return jsonify(error="Clave incorrecta"), 401
        session.clear()
        session["autenticado"] = True
        return jsonify(ok=True)

    @app.get("/api/estado")
    @autenticado
    def estado():
        return jsonify(motor.estado())

    @app.get("/api/radar")
    @autenticado
    def mercado_spot():
        try:
            return jsonify(radar())
        except (OSError, ValueError, TypeError):
            return jsonify(error="Cotizaciones de MEXC no disponibles"), 503

    @app.get("/api/velas-btc")
    @autenticado
    def grafica_btc():
        try:
            return jsonify(velas_btc())
        except (OSError, ValueError, TypeError, KeyError):
            return jsonify(error="Velas de BTC/USDT no disponibles"), 503

    @app.get("/api/demo")
    @autenticado
    def demo():
        return jsonify(resultado_demo())

    @app.get("/api/senales-spot")
    @autenticado
    def condiciones_spot():
        return jsonify(senales_spot())

    @app.route("/api/orden-real", methods=["GET", "POST"])
    @app.route("/api/v3/order", methods=["GET", "POST"])
    def orden_real_bloqueada():
        return jsonify(error="La ejecución real está bloqueada. Usa el simulador Paper."), 403

    @app.post("/api/control/<accion>")
    @autenticado
    def control(accion):
        if accion not in ("iniciar", "pausar", "detener", "nueva"):
            return jsonify(error="Acción desconocida"), 400
        return jsonify(modo=motor.control(accion))

    @app.get("/api/corridas")
    @autenticado
    def corridas():
        return jsonify(motor.corridas())

    @app.get("/api/corridas/<int:identificador>")
    @autenticado
    def corrida_archivada(identificador):
        corrida = motor.corrida_archivada(identificador)
        if corrida is None:
            return jsonify(error="Corrida no encontrada"), 404
        return jsonify(corrida)

    @app.get("/api/paper-vivo")
    @autenticado
    def estado_vivo():
        return jsonify(vivo.estado()) if vivo else (jsonify(error="Paper en vivo no disponible"), 503)

    @app.post("/api/paper-vivo/<accion>")
    @autenticado
    def control_vivo(accion):
        if vivo is None:
            return jsonify(error="Paper en vivo no disponible"), 503
        if accion not in ("iniciar", "pausar", "detener"):
            return jsonify(error="Acción desconocida"), 400
        return jsonify(modo=vivo.control(accion))

    return app


def programar(motor, intervalo, terminar):
    while not terminar.wait(intervalo):
        try:
            motor.avanzar()
        except Exception:
            logging.exception("Fallo del ciclo Paper")
            if isinstance(motor, Motor):
                motor.evento("fallo_ciclo", {})
            motor.control("pausar")


def clave_local(ruta):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as archivo:
            archivo.write(secrets.token_urlsafe(32) + "\n")
    except FileExistsError:
        pass
    clave = ruta.read_text().strip()
    if len(clave) < 24:
        raise ValueError("La clave local debe tener al menos 24 caracteres")
    return clave


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--puerto", type=int, default=18766)
    parser.add_argument("--intervalo", type=float, default=3)
    parser.add_argument("--db", type=Path, default=BASE / "work/paper/ciclos.sqlite")
    parser.add_argument("--replay", type=Path, default=BASE / "work/ml/paper-btc-replay-va.json")
    parser.add_argument("--clave", type=Path, default=BASE / "work/paper/clave.txt")
    args = parser.parse_args()
    if args.intervalo <= 0:
        parser.error("El intervalo debe ser positivo")
    if not (UI / "index.html").is_file():
        parser.error("Compila primero el panel con npm run build dentro de paper/ui")
    args.db.parent.mkdir(parents=True, exist_ok=True)
    bloqueo = args.db.resolve().with_suffix(".lock")
    with bloqueo.open("a") as candado:
        try:
            fcntl.flock(candado, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.exit(1, "Ya hay un servidor Paper usando esta bitácora.\n")
        # Reserva el puerto antes de inicializar carteras o restaurar el estado.
        with make_server("127.0.0.1", args.puerto, Flask(__name__), threaded=True) as servidor:
            clave = clave_local(args.clave)
            motor = Motor(args.db, args.replay)
            vivo = PaperVivo(args.db.with_name(args.db.stem + "-btc-prospectivo-20261126.sqlite"))
            servidor.app = crear_app(motor, clave, vivo)
            terminar = Event()
            Thread(target=programar, args=(motor, args.intervalo, terminar), daemon=True).start()
            Thread(target=programar, args=(vivo, 30, terminar), daemon=True).start()
            print(f"Panel Paper en http://127.0.0.1:{servidor.port}/ · clave local en {args.clave}", flush=True)
            try:
                servidor.serve_forever()
            finally:
                terminar.set()


if __name__ == "__main__":
    main()
