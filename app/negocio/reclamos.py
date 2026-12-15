"""Reclamos vinculados al registro de asistencia y a su historial."""

from ..auxiliares.errores import ErrorNegocio, exigir
from ..auxiliares.validaciones import validar_texto
from ..datos.conexion import database
from ..modelos.entidades import Auditoria, Reclamo, Usuario
from ..modelos.enums import EstadoAsistencia, RolUsuario
from ..modelos.enums import EstadoReclamo as ER
from .asistencia import cambiar_estado
from .auditoria import auditoria
from .eventos import notificar
from .permisos import exigir_permiso, exigir_registro_propio


def historial(registro):
    return (
        Auditoria.select()
        .where(Auditoria.entidad == "registro", Auditoria.entidad_id == registro.id)
        .order_by(Auditoria.fecha)
    )


def exigir_reclamable(registro):
    """Solo una inasistencia se puede reclamar: los demás estados ya cuentan a favor."""
    if registro.estado != EstadoAsistencia.AUS.value:
        raise ErrorNegocio("Solo se puede reclamar una inasistencia.")


def presentar(estudiante, registro, descripcion):
    exigir_permiso(estudiante, "presentar_reclamo")
    exigir_registro_propio(estudiante, registro)
    exigir_reclamable(registro)
    descripcion = exigir(validar_texto(descripcion, "Descripción", 500, 10))
    if registro.reclamos.where(Reclamo.estado == ER.PEND.value).exists():
        raise ErrorNegocio("Ya existe un reclamo pendiente para este registro.")
    reclamo = Reclamo.create(registro=registro, descripcion=descripcion)
    auditoria.registrar(estudiante, "presentar_reclamo", "reclamo", reclamo.id)
    for secretaria in Usuario.select().where(
        Usuario.rol == RolUsuario.SEC.value, Usuario.habilitado == True
    ):
        notificar(secretaria, f"Nuevo reclamo #{reclamo.id} de {estudiante}.")
    return reclamo


def resolver(usuario, reclamo, aceptar, respuesta, nuevo_estado=""):
    exigir_permiso(usuario, "gestionar_reclamo")
    if reclamo.estado != ER.PEND.value:
        raise ErrorNegocio("El reclamo ya fue resuelto.")
    respuesta = exigir(validar_texto(respuesta, "Respuesta", 500, 5))
    with database.atomic():
        reclamo.estado = (ER.ACEP if aceptar else ER.RECH).value
        reclamo.respuesta, reclamo.resuelto_por = respuesta, usuario
        reclamo.save()
        if aceptar:
            cambiar_estado(
                usuario,
                reclamo.registro,
                nuevo_estado,
                f"Reclamo #{reclamo.id}: {respuesta}",
            )
        auditoria.registrar(
            usuario,
            "resolver_reclamo",
            "reclamo",
            reclamo.id,
            respuesta,
            nuevo=reclamo.estado,
        )
        notificar(
            reclamo.registro.inscripcion.estudiante,
            f"Tu reclamo #{reclamo.id} fue {reclamo.estado}: {respuesta}",
        )
