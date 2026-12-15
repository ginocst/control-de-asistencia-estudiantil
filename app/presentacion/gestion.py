"""Módulo de validación de justificaciones, reclamos y alertas."""

from flask import (
    Blueprint,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)

from ..modelos.entidades import Alerta, Justificacion, Reclamo
from ..modelos.enums import EstadoAsistencia
from ..negocio import justificaciones, permisos, reclamos
from .comun import requiere

bp = Blueprint("gestion", __name__)


def _visibles(consulta):
    ids = {c.id for c in permisos.cursos_visibles(g.usuario)}
    return [x for x in consulta if x.registro.sesion.curso_id in ids]


@bp.get("/justificaciones")
@requiere("validar_justificacion")
def lista_justificaciones():
    consulta = Justificacion.select().order_by(
        Justificacion.estado != "pendiente", Justificacion.id.desc()
    )
    return render_template("justificaciones.html", lista=_visibles(consulta))


@bp.post("/justificaciones/<int:jid>")
@requiere("validar_justificacion")
def resolver_justificacion(jid):
    justificaciones.resolver(
        g.usuario,
        Justificacion.get_by_id(jid),
        request.form.get("decision") == "aprobar",
        request.form.get("respuesta"),
    )
    flash("Justificación resuelta.", "ok")
    return redirect(url_for("gestion.lista_justificaciones"))


@bp.errorhandler(justificaciones.ErrorNegocio)
def volver(error):
    flash(str(error), "error")
    destino = (
        "gestion.lista_reclamos"
        if "/reclamos" in request.path
        else "gestion.lista_justificaciones"
    )
    return redirect(url_for(destino))


@bp.get("/justificaciones/<int:jid>/documento")
@requiere()
def documento(jid):
    """El adjunto no es público: solo su autor o quien puede validarlo."""
    j = Justificacion.get_by_id(jid)
    if j.registro.inscripcion.estudiante_id != g.usuario.id:
        permisos.exigir_permiso(g.usuario, "validar_justificacion")
        permisos.exigir_curso(g.usuario, j.registro.sesion.curso)
    return send_from_directory(
        justificaciones.carpeta_adjuntos(),
        j.documento,
        as_attachment=True,
        download_name=j.nombre_original,
    )


@bp.get("/reclamos")
@requiere("gestionar_reclamo")
def lista_reclamos():
    consulta = Reclamo.select().order_by(
        Reclamo.estado != "pendiente", Reclamo.id.desc()
    )
    filas = [(r, list(reclamos.historial(r.registro))) for r in consulta]
    return render_template(
        "reclamos.html", filas=filas, estados=EstadoAsistencia.valores()
    )


@bp.post("/reclamos/<int:rid>")
@requiere("gestionar_reclamo")
def resolver_reclamo(rid):
    reclamos.resolver(
        g.usuario,
        Reclamo.get_by_id(rid),
        request.form.get("decision") == "aceptar",
        request.form.get("respuesta"),
        request.form.get("nuevo_estado"),
    )
    flash("Reclamo resuelto.", "ok")
    return redirect(url_for("gestion.lista_reclamos"))


@bp.get("/alertas")
@requiere("ver_alertas")
def alertas():
    ids = {c.id for c in permisos.cursos_visibles(g.usuario)}
    lista = [
        a
        for a in Alerta.select().order_by(Alerta.activa.desc(), Alerta.id.desc())
        if a.inscripcion.curso_id in ids
    ]
    return render_template("alertas.html", lista=lista)
