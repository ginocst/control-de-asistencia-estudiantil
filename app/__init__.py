"""Fábrica de la aplicación web: seguridad transversal, sesión y manejo de errores."""

import logging
from datetime import timedelta

from flask import (
    Flask,
    abort,  # noqa: F401
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_wtf.csrf import CSRFError, CSRFProtect
from peewee import DoesNotExist
from werkzeug.exceptions import HTTPException

from .auxiliares.errores import AccesoDenegado, ErrorNegocio
from .config import Configuracion
from .datos.conexion import database, inicializar
from .modelos.entidades import TABLAS, Notificacion, Usuario
from .negocio.auditoria import auditoria
from .negocio.permisos import puede

csrf = CSRFProtect()

CABECERAS = {
    "Content-Security-Policy": "default-src 'none'; style-src 'self'; script-src 'self'; "
    "img-src 'self'; form-action 'self'; base-uri 'none'; "
    "frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


def create_app(ruta_sqlite=None, pruebas=False):
    config = Configuracion()
    app = Flask(__name__, template_folder="plantillas")
    app.config.update(
        SECRET_KEY=config.secret_key,
        TESTING=pruebas,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=config.cookie_secure,
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=config.minutos_sesion),
        MAX_CONTENT_LENGTH=config.max_adjunto + 512 * 1024,
        WTF_CSRF_ENABLED=not pruebas,
    )
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s"
    )
    inicializar(config, ruta_sqlite)
    database.create_tables(TABLAS, safe=True)
    csrf.init_app(app)

    from .presentacion import admin, api, auth, docencia, estudiante, gestion, reportes

    for modulo in (auth, docencia, estudiante, gestion, reportes, admin, api):
        app.register_blueprint(modulo.bp)

    @app.before_request
    def abrir():
        database.connect(reuse_if_open=True)
        g.usuario = None
        if "uid" in session:
            usuario = Usuario.get_or_none(Usuario.id == session["uid"])
            # Cambiar contraseña, rol o estado invalida las sesiones abiertas.
            if (
                usuario
                and usuario.habilitado
                and session.get("huella") == auth.huella(usuario)
            ):
                g.usuario = usuario
            else:
                session.clear()

    @app.teardown_request
    def cerrar(_error):
        if not database.is_closed() and not pruebas:
            database.close()

    @app.after_request
    def proteger(respuesta):
        respuesta.headers.update(CABECERAS)
        if config.cookie_secure:
            respuesta.headers["Strict-Transport-Security"] = "max-age=31536000"
        if request.endpoint != "static":
            respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    @app.context_processor
    def contexto():
        pendientes = 0
        if g.get("usuario"):
            pendientes = g.usuario.notificaciones.where(
                Notificacion.leida == False
            ).count()  # noqa: E712
        return {"usuario": g.get("usuario"), "puede": puede, "sin_leer": pendientes}

    def pagina_error(codigo, mensaje):
        return render_template("error.html", codigo=codigo, mensaje=mensaje), codigo

    @app.errorhandler(ErrorNegocio)
    def error_negocio(error):
        flash(str(error), "error")
        destino = request.path if request.method == "POST" else url_for("auth.inicio")
        return redirect(destino)

    @app.errorhandler(AccesoDenegado)
    def denegado(error):
        auditoria.registrar(
            g.get("usuario"),
            "acceso_denegado",
            motivo=f"{request.path} ({error})",
            ip=request.remote_addr or "",
        )
        return pagina_error(403, "No tiene permiso para acceder a este recurso.")

    @app.errorhandler(DoesNotExist)
    def no_existe(_error):
        return pagina_error(404, "El recurso solicitado no existe.")

    @app.errorhandler(CSRFError)
    def csrf_invalido(_error):
        return pagina_error(
            400, "El formulario expiró o no es válido. Recargue la página."
        )

    @app.errorhandler(HTTPException)
    def error_http(error):
        mensajes = {
            403: "No tiene permiso para acceder a este recurso.",
            404: "La página no existe.",
            405: "Método no permitido.",
            413: "El archivo enviado es demasiado grande.",
        }
        return pagina_error(
            error.code, mensajes.get(error.code, "No se pudo procesar la solicitud.")
        )

    @app.errorhandler(Exception)
    def inesperado(error):
        # El detalle queda en el log del servidor; al usuario no se le muestra la traza.
        app.logger.exception("Error no controlado", exc_info=error)
        return pagina_error(
            500, "Ocurrió un error inesperado. El equipo de TI puede revisarlo."
        )

    return app
