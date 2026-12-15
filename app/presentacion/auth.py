import hashlib

from flask import (
    Blueprint,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from ..auxiliares.errores import ErrorNegocio
from ..negocio.autenticacion import autenticar, cambiar_clave
from .comun import requiere

bp = Blueprint("auth", __name__)


def huella(usuario):
    return hashlib.sha256(f"{usuario.clave_hash}{usuario.rol}".encode()).hexdigest()[
        :24
    ]


def iniciar_sesion(usuario):
    session.clear()  # Evita la fijación de sesión
    session.permanent = True
    session["uid"], session["huella"] = usuario.id, huella(usuario)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        try:
            usuario = autenticar(
                request.form.get("correo"),
                request.form.get("clave"),
                request.remote_addr or "",
            )
        except ErrorNegocio as error:
            flash(str(error), "error")
            return render_template("login.html"), 401
        iniciar_sesion(usuario)
        return redirect(url_for("auth.inicio"))
    return render_template("login.html")


@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


@bp.get("/")
@requiere()
def inicio():
    return render_template("inicio.html")


@bp.route("/cuenta", methods=["GET", "POST"])
@requiere()
def cuenta():
    if request.method == "POST":
        cambiar_clave(g.usuario, request.form.get("actual"), request.form.get("nueva"))
        iniciar_sesion(g.usuario)
        flash("Contraseña actualizada.", "ok")
        return redirect(url_for("auth.cuenta"))
    return render_template("cuenta.html")


@bp.route("/notificaciones", methods=["GET", "POST"])
@requiere()
def notificaciones():
    from ..modelos.entidades import Notificacion

    propias = Notificacion.usuario == g.usuario
    if request.method == "POST":
        Notificacion.update(leida=True).where(propias).execute()
        return redirect(url_for("auth.notificaciones"))
    lista = (
        Notificacion.select().where(propias).order_by(Notificacion.id.desc()).limit(100)
    )
    return render_template("notificaciones.html", lista=lista)
