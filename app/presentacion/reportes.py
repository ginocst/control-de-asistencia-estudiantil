"""Módulo de reportería y panel de indicadores."""

from flask import Blueprint, Response, g, render_template, request

from ..modelos.entidades import PeriodoAcademico, Sede
from ..modelos.enums import Modalidad
from ..negocio import permisos, reportes
from ..negocio.auditoria import auditoria
from .comun import requiere

bp = Blueprint("reportes", __name__)

FORMATOS = {
    "xlsx": (
        reportes.a_excel,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ),
    "pdf": (reportes.a_pdf, "application/pdf"),
}


def _filtros():
    return {k: request.args.get(k, "") for k in reportes.FILTROS}


@bp.get("/reportes")
@requiere("generar_reportes")
def ver():
    cursos = list(permisos.cursos_visibles(g.usuario))
    opciones = {
        "sede": [(str(s.id), s.nombre) for s in Sede.select()],
        "carrera": [(c, c) for c in sorted({c.asignatura.carrera for c in cursos})],
        "periodo": [(str(p.id), p.nombre) for p in PeriodoAcademico.select()],
        "asignatura": sorted(
            {(str(c.asignatura_id), str(c.asignatura)) for c in cursos}
        ),
        "curso": [(str(c.id), str(c)) for c in cursos],
        "modalidad": [(m, m) for m in Modalidad.valores()],
    }
    filtros = _filtros()
    return render_template(
        "reportes.html",
        opciones=opciones,
        filtros=filtros,
        columnas=reportes.COLUMNAS,
        filas=reportes.generar(g.usuario, filtros),
    )


@bp.get("/reportes/exportar.<formato>")
@requiere("generar_reportes")
def exportar(formato):
    if formato not in FORMATOS:
        return render_template(
            "error.html", codigo=404, mensaje="Formato no disponible."
        ), 404
    generador, tipo = FORMATOS[formato]
    contenido = generador(reportes.generar(g.usuario, _filtros()))
    auditoria.registrar(g.usuario, "exportar_reporte", nuevo=formato)
    return Response(
        contenido,
        mimetype=tipo,
        headers={
            "Content-Disposition": f"attachment; filename=reporte_asistencia.{formato}"
        },
    )


@bp.get("/panel")
@requiere("ver_panel")
def panel():
    return render_template("panel.html", indicadores=reportes.indicadores(g.usuario))
