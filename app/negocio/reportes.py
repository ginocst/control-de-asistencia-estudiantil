"""Reportes con filtros, exportación e indicadores."""

import io
from collections import defaultdict
from datetime import datetime
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Font
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

from ..modelos.entidades import Curso, Inscripcion, RegistroAsistencia, Sesion, Usuario
from ..modelos.enums import EstadoAsistencia as EA
from .permisos import cursos_visibles, exigir_permiso
from .reglas import calcular_porcentaje_asistencia, esta_en_riesgo, minimo_para

COLUMNAS = [
    "Sede",
    "Carrera",
    "Periodo",
    "Curso",
    "RUT",
    "Estudiante",
    "Sesiones",
    "Presentes",
    "Justificadas",
    "Ausentes",
    "% asistencia",
    "Mínimo",
    "En riesgo",
]
FILTROS = ("sede", "carrera", "periodo", "asignatura", "curso", "modalidad")


def _cursos(usuario, filtros):
    for curso in cursos_visibles(usuario).order_by(Curso.id):
        valores = {
            "sede": str(curso.sede_id),
            "carrera": curso.asignatura.carrera,
            "periodo": str(curso.periodo_id),
            "asignatura": str(curso.asignatura_id),
            "curso": str(curso.id),
        }
        if all(not filtros.get(k) or filtros[k] == v for k, v in valores.items()):
            yield curso


def _filas(usuario, filtros):
    for curso in _cursos(usuario, filtros):
        consulta = (
            RegistroAsistencia.select(
                RegistroAsistencia.inscripcion, RegistroAsistencia.estado
            )
            .join(Sesion)
            .where(Sesion.curso == curso)
        )
        if filtros.get("modalidad"):
            consulta = consulta.where(Sesion.modalidad == filtros["modalidad"])
        conteo = defaultdict(lambda: defaultdict(int))
        for registro in consulta:
            conteo[registro.inscripcion_id][registro.estado] += 1
        minimo = minimo_para(curso)
        for ins in (
            Inscripcion.select(Inscripcion, Usuario)
            .join(Usuario)
            .where(Inscripcion.curso == curso)
            .order_by(Usuario.apellido)
        ):
            c = conteo.get(ins.id)
            if not c:
                continue
            total = sum(c.values())
            pct = calcular_porcentaje_asistencia(total - c[EA.AUS.value], total)
            yield [
                curso.sede.nombre,
                curso.asignatura.carrera,
                curso.periodo.nombre,
                str(curso),
                ins.estudiante.rut,
                str(ins.estudiante),
                total,
                c[EA.PRES.value],
                c[EA.JUST.value],
                c[EA.AUS.value],
                float(pct),
                float(minimo),
                "Sí" if esta_en_riesgo(pct, minimo) else "No",
            ]


def generar(usuario, filtros):
    exigir_permiso(usuario, "generar_reportes")
    return list(_filas(usuario, filtros))


def _celda_segura(valor):
    """Evita inyección de fórmulas al abrir el archivo en una planilla."""
    if isinstance(valor, str) and valor.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + valor
    return valor


def a_excel(filas):
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Asistencia"
    hoja.append(COLUMNAS)
    for celda in hoja[1]:
        celda.font = Font(bold=True)
    for fila in filas:
        hoja.append([_celda_segura(v) for v in fila])
    for letra, ancho in zip(
        "ABCDEFGHIJKLM", (14, 22, 10, 38, 13, 26, 10, 10, 13, 10, 13, 9, 10)
    ):
        hoja.column_dimensions[letra].width = ancho
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def a_pdf(filas):
    salida = io.BytesIO()
    estilos = getSampleStyleSheet()
    doc = SimpleDocTemplate(
        salida, pagesize=landscape(A4), leftMargin=20, rightMargin=20
    )
    celda = estilos["BodyText"].clone("celda", fontSize=7, leading=9)
    datos = [[Paragraph(f"<b>{escape(str(v))}</b>", celda) for v in COLUMNAS]]
    datos += [[Paragraph(escape(str(v)), celda) for v in fila] for fila in filas]
    tabla = Table(
        datos,
        repeatRows=1,
        colWidths=[55, 75, 40, 110, 55, 80, 45, 48, 55, 45, 50, 40, 40],
    )
    tabla.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    doc.build(
        [
            Paragraph(
                "Reporte de asistencia - Instituto Profesional Horizonte",
                estilos["Title"],
            ),
            Paragraph(
                f"Generado el {datetime.now():%d-%m-%Y %H:%M}. Contiene datos personales: "
                "uso institucional.",
                estilos["Normal"],
            ),
            tabla,
        ]
    )
    return salida.getvalue()


def indicadores(usuario, filtros=None):
    exigir_permiso(usuario, "ver_panel")
    filas = list(_filas(usuario, filtros or {}))

    def agrupar(columna):
        grupos = defaultdict(
            lambda: {"sesiones": 0, "asistidas": 0, "riesgo": set(), "total": set()}
        )
        for f in filas:
            g = grupos[f[columna]]
            g["sesiones"] += f[6]
            g["asistidas"] += f[6] - f[9]
            g["total"].add(f[4])
            if f[12] == "Sí":
                g["riesgo"].add(f[4])
        return [
            {
                "nombre": k,
                "promedio": float(
                    calcular_porcentaje_asistencia(g["asistidas"], g["sesiones"])
                ),
                "estudiantes": len(g["total"]),
                "en_riesgo": len(g["riesgo"]),
            }
            for k, g in sorted(grupos.items())
        ]

    return {"sede": agrupar(0), "carrera": agrupar(1), "periodo": agrupar(2)}
