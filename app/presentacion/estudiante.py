"""Módulo del estudiante: consulta, justificaciones y reclamos."""

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from ..auxiliares.errores import ErrorNegocio
from ..modelos.entidades import (
    Inscripcion,
    Justificacion,
    Reclamo,
    RegistroAsistencia,
    Sesion,
)
from ..negocio import justificaciones, permisos, reclamos, reglas
from .comun import requiere

bp = Blueprint("estudiante", __name__, url_prefix="/mi-asistencia")


def _propio(registro_id):
    registro = RegistroAsistencia.get_by_id(registro_id)
    permisos.exigir_registro_propio(g.usuario, registro)
    return registro


@bp.get("")
@requiere("consultar_mi_asistencia")
def resumen():
    filas = [
        (i, reglas.resumen(i))
        for i in Inscripcion.select().where(Inscripcion.estudiante == g.usuario)
    ]
    return render_template("mi_asistencia.html", filas=filas)


@bp.get("/<int:inscripcion_id>")
@requiere("consultar_mi_asistencia")
def detalle(inscripcion_id):
    inscripcion = Inscripcion.get_by_id(inscripcion_id)
    if inscripcion.estudiante_id != g.usuario.id:
        raise permisos.AccesoDenegado("inscripción ajena")
    registros = (
        RegistroAsistencia.select(RegistroAsistencia, Sesion)
        .join(Sesion)
        .where(RegistroAsistencia.inscripcion == inscripcion)
        .order_by(Sesion.fecha.desc())
    )
    return render_template(
        "detalle.html",
        inscripcion=inscripcion,
        registros=registros,
        datos=reglas.resumen(inscripcion),
    )


@bp.route("/registro/<int:registro_id>/justificar", methods=["GET", "POST"])
@requiere("presentar_justificacion")
def justificar(registro_id):
    registro = _propio(registro_id)
    if request.method == "POST":
        archivo = request.files.get("documento")
        if not archivo or not archivo.filename:
            raise ErrorNegocio("Debe adjuntar un documento.")
        justificaciones.presentar(
            g.usuario,
            registro,
            request.form.get("motivo"),
            archivo.filename,
            archivo.read(),
        )
        flash("Justificación enviada. Estado: pendiente.", "ok")
        return redirect(url_for("estudiante.solicitudes"))
    return render_template("justificar.html", registro=registro)


@bp.route("/registro/<int:registro_id>/reclamar", methods=["GET", "POST"])
@requiere("presentar_reclamo")
def reclamar(registro_id):
    registro = _propio(registro_id)
    reclamos.exigir_reclamable(registro)
    if request.method == "POST":
        reclamos.presentar(g.usuario, registro, request.form.get("descripcion"))
        flash("Reclamo enviado.", "ok")
        return redirect(url_for("estudiante.solicitudes"))
    return render_template(
        "reclamar.html", registro=registro, historial=reclamos.historial(registro)
    )


@bp.get("/solicitudes")
@requiere("consultar_mi_asistencia")
def solicitudes():
    def propias(modelo):
        return (
            modelo.select()
            .join(RegistroAsistencia)
            .join(Inscripcion)
            .where(Inscripcion.estudiante == g.usuario)
            .order_by(modelo.id.desc())
        )

    return render_template(
        "solicitudes.html",
        justificaciones=propias(Justificacion),
        reclamos=propias(Reclamo),
    )
