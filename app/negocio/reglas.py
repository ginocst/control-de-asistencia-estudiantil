"""Cálculo de porcentajes de asistencia y alertas de riesgo."""

from decimal import Decimal

from ..modelos.entidades import Alerta, RegistroAsistencia, ReglaAsistencia
from ..modelos.enums import EstadoAsistencia

MINIMO_POR_DEFECTO = Decimal("75.00")


def calcular_porcentaje_asistencia(asistidas, total):
    if total <= 0:
        return Decimal("0.00")
    return (Decimal(asistidas) * 100 / Decimal(total)).quantize(Decimal("0.01"))


def esta_en_riesgo(porcentaje, minimo):
    return Decimal(porcentaje) < Decimal(minimo)


def minimo_para(curso):
    regla = ReglaAsistencia.get_or_none(
        ReglaAsistencia.carrera == curso.asignatura.carrera,
        ReglaAsistencia.periodo == curso.periodo,
        ReglaAsistencia.habilitado == True,
    )
    return regla.porcentaje_minimo if regla else MINIMO_POR_DEFECTO


def resumen(inscripcion):
    """Una inasistencia justificada cuenta como asistida."""
    estados = [
        r.estado
        for r in RegistroAsistencia.select(RegistroAsistencia.estado).where(
            RegistroAsistencia.inscripcion == inscripcion
        )
    ]
    asistidas = sum(1 for e in estados if e != EstadoAsistencia.AUS.value)
    porcentaje = calcular_porcentaje_asistencia(asistidas, len(estados))
    minimo = minimo_para(inscripcion.curso)
    return {
        "total": len(estados),
        "asistidas": asistidas,
        "ausencias": len(estados) - asistidas,
        "porcentaje": porcentaje,
        "minimo": minimo,
        "en_riesgo": bool(estados) and esta_en_riesgo(porcentaje, minimo),
    }


def evaluar_riesgo(inscripcion, notificar, coordinadores):
    datos = resumen(inscripcion)
    activa = Alerta.get_or_none(
        Alerta.inscripcion == inscripcion, Alerta.activa == True
    )
    if not datos["en_riesgo"]:
        if activa:
            activa.activa = False
            activa.save()
        return
    if activa:
        return
    estudiante, curso = inscripcion.estudiante, inscripcion.curso
    destinatarios = [estudiante, *coordinadores(curso.asignatura.carrera)]
    Alerta.create(
        inscripcion=inscripcion,
        porcentaje=datos["porcentaje"],
        destinatarios=", ".join(u.correo for u in destinatarios),
    )
    for usuario in destinatarios:
        notificar(
            usuario,
            f"Riesgo de asistencia: {estudiante} en {curso} "
            f"({datos['porcentaje']}%, mínimo {datos['minimo']}%).",
        )


def reevaluar_curso_set(cursos):
    """Recalcula el riesgo de los estudiantes cuando cambia un porcentaje mínimo."""
    from .eventos import coordinadores, notificar

    for curso in cursos:
        for inscripcion in curso.inscripciones:
            evaluar_riesgo(inscripcion, notificar, coordinadores)
