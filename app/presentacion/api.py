"""API REST de solo lectura (usa la misma sesión y permisos que la interfaz)."""

from flask import Blueprint, g, jsonify

from ..modelos.entidades import Inscripcion
from ..negocio import reglas, reportes
from .comun import requiere

bp = Blueprint("api", __name__, url_prefix="/api/v1")


@bp.get("/mi-asistencia")
@requiere("consultar_mi_asistencia")
def mi_asistencia():
    salida = []
    for i in Inscripcion.select().where(Inscripcion.estudiante == g.usuario):
        r = reglas.resumen(i)
        salida.append(
            {
                "curso": str(i.curso),
                "sesiones": r["total"],
                "asistidas": r["asistidas"],
                "porcentaje": float(r["porcentaje"]),
                "minimo": float(r["minimo"]),
                "en_riesgo": r["en_riesgo"],
            }
        )
    return jsonify(salida)


@bp.get("/indicadores")
@requiere("ver_panel")
def indicadores():
    return jsonify(reportes.indicadores(g.usuario))
