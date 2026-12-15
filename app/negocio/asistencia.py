"""Registro, corrección y consulta de la asistencia."""

from datetime import datetime, timedelta

from ..auxiliares.errores import AccesoDenegado, ErrorNegocio, exigir
from ..auxiliares.validaciones import (
    validar_estado_asistencia,
    validar_fecha,
    validar_motivo,
)
from ..datos.conexion import database
from ..modelos.entidades import Inscripcion, RegistroAsistencia, Usuario
from .auditoria import auditoria
from .eventos import asistencia_registrada
from .permisos import exigir_curso, exigir_permiso
from .sesiones import FabricaSesiones


def nomina(curso):
    return (
        Inscripcion.select(Inscripcion, Usuario)
        .join(Usuario)
        .where(
            Inscripcion.curso == curso,
            Inscripcion.habilitado == True,
            Usuario.habilitado == True,
        )
        .order_by(Usuario.apellido, Usuario.nombre)
    )


def registrar_sesion(docente, curso, fecha_texto, modalidad, estados):
    """estados: {id_inscripcion: estado}. Todo se guarda o nada (transacción)."""
    exigir_permiso(docente, "registrar_asistencia")
    exigir_curso(docente, curso)
    if not curso.vigente:
        raise ErrorNegocio("El curso está inactivo: no se puede registrar asistencia.")
    fecha = exigir(validar_fecha(fecha_texto, "%Y-%m-%dT%H:%M"))
    if fecha > datetime.now() + timedelta(minutes=15):
        raise ErrorNegocio("No se puede registrar asistencia de una sesión futura.")
    if not (curso.periodo.fecha_inicio <= fecha.date() <= curso.periodo.fecha_fin):
        raise ErrorNegocio("La fecha está fuera del periodo académico del curso.")
    if curso.sesiones.where(curso.sesiones.model.fecha == fecha).exists():
        raise ErrorNegocio("Ya existe una sesión de este curso en esa fecha y hora.")
    inscripciones = list(nomina(curso))
    if not inscripciones:
        raise ErrorNegocio("El curso no tiene estudiantes inscritos.")
    limpios = {
        i.id: exigir(validar_estado_asistencia(estados.get(i.id, "")))
        for i in inscripciones
    }

    with database.atomic():
        sesion = FabricaSesiones.crear(curso, modalidad, fecha)
        for inscripcion in inscripciones:
            registro = RegistroAsistencia.create(
                sesion=sesion, inscripcion=inscripcion, estado=limpios[inscripcion.id]
            )
            asistencia_registrada.publicar(registro)
        auditoria.registrar(
            docente,
            "registrar_sesion",
            "sesion",
            sesion.id,
            nuevo=f"{len(inscripciones)} registros",
        )
    return sesion


def cambiar_estado(usuario, registro, estado, motivo, accion="corregir_registro"):
    """Único punto donde se modifica un registro: siempre audita y recalcula."""
    motivo = exigir(validar_motivo(motivo or ""))
    estado = exigir(validar_estado_asistencia(estado or ""))
    if estado == registro.estado:
        raise ErrorNegocio("El registro ya tiene ese estado.")
    with database.atomic():
        anterior, registro.estado = registro.estado, estado
        registro.save()
        auditoria.registrar(
            usuario, accion, "registro", registro.id, motivo, anterior, estado
        )
        asistencia_registrada.publicar(registro)


def corregir(usuario, registro, estado, motivo):
    exigir_permiso(usuario, "corregir_registro")
    exigir_curso(usuario, registro.sesion.curso)
    if registro.inscripcion.estudiante_id == usuario.id:
        raise AccesoDenegado("registro propio")
    cambiar_estado(usuario, registro, estado, motivo)
