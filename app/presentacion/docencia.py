"""Módulo de cursos y registro de asistencia."""

from datetime import datetime

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from ..modelos.entidades import Curso, RegistroAsistencia, Sesion
from ..modelos.enums import EstadoAsistencia, Modalidad
from ..negocio import asistencia, permisos, reclamos, reglas
from .comun import requiere

bp = Blueprint("docencia", __name__)


@bp.get("/cursos")
@requiere("ver_curso")
def cursos():
    vigentes = [c for c in permisos.cursos_visibles(g.usuario) if c.vigente]
    return render_template("cursos.html", cursos=vigentes)


@bp.get("/cursos/<int:curso_id>")
@requiere("ver_curso")
def curso(curso_id):
    curso = Curso.get_by_id(curso_id)
    permisos.exigir_curso(g.usuario, curso)
    filas = [(i, reglas.resumen(i)) for i in asistencia.nomina(curso)]
    sesiones = curso.sesiones.order_by(Sesion.fecha.desc())
    return render_template("curso.html", curso=curso, filas=filas, sesiones=sesiones)


@bp.route("/cursos/<int:curso_id>/asistencia", methods=["GET", "POST"])
@requiere("registrar_asistencia")
def registrar(curso_id):
    curso = Curso.get_by_id(curso_id)
    permisos.exigir_curso(g.usuario, curso)
    if request.method == "POST":
        estados = {
            int(k[7:]): v
            for k, v in request.form.items()
            if k.startswith("estado_") and k[7:].isdigit()
        }
        sesion = asistencia.registrar_sesion(
            g.usuario,
            curso,
            request.form.get("fecha"),
            request.form.get("modalidad"),
            estados,
        )
        flash("Asistencia guardada.", "ok")
        return redirect(url_for("docencia.sesion", sesion_id=sesion.id))
    return render_template(
        "registrar.html",
        curso=curso,
        nomina=asistencia.nomina(curso),
        ahora=datetime.now().strftime("%Y-%m-%dT%H:%M"),
        modalidades=Modalidad.valores(),
        estados=EstadoAsistencia.valores(),
    )


@bp.get("/sesiones/<int:sesion_id>")
@requiere("ver_curso")
def sesion(sesion_id):
    sesion = Sesion.get_by_id(sesion_id)
    permisos.exigir_curso(g.usuario, sesion.curso)
    registros = sorted(sesion.registros, key=lambda r: str(r.inscripcion.estudiante))
    return render_template("sesion.html", sesion=sesion, registros=registros)


@bp.route("/registros/<int:registro_id>/corregir", methods=["GET", "POST"])
@requiere("corregir_registro")
def corregir(registro_id):
    registro = RegistroAsistencia.get_by_id(registro_id)
    permisos.exigir_curso(g.usuario, registro.sesion.curso)
    if request.method == "POST":
        asistencia.corregir(
            g.usuario, registro, request.form.get("estado"), request.form.get("motivo")
        )
        flash("Registro corregido y auditado.", "ok")
        return redirect(url_for("docencia.corregir", registro_id=registro.id))
    return render_template(
        "corregir.html",
        registro=registro,
        historial=reclamos.historial(registro),
        estados=EstadoAsistencia.valores(),
    )
