"""Justificaciones de inasistencia con documento adjunto."""

import uuid

from ..auxiliares.errores import ErrorNegocio, exigir
from ..auxiliares.validaciones import validar_motivo, validar_texto
from ..config import Configuracion
from ..datos.conexion import database
from ..modelos.entidades import Justificacion
from ..modelos.enums import EstadoAsistencia
from ..modelos.enums import EstadoJustificacion as EJ
from .asistencia import cambiar_estado
from .auditoria import auditoria
from .eventos import notificar
from .permisos import exigir_curso, exigir_permiso, exigir_registro_propio

# extensión permitida -> firma inicial del archivo (no se confía en el nombre ni en el navegador)
FIRMAS = {
    "pdf": b"%PDF-",
    "png": b"\x89PNG\r\n\x1a\n",
    "jpg": b"\xff\xd8\xff",
    "jpeg": b"\xff\xd8\xff",
}


def carpeta_adjuntos():
    ruta = Configuracion().instancia / "adjuntos"
    ruta.mkdir(parents=True, exist_ok=True)
    return ruta


def presentar(estudiante, registro, motivo, nombre_archivo, contenido):
    exigir_permiso(estudiante, "presentar_justificacion")
    exigir_registro_propio(estudiante, registro)
    motivo = exigir(validar_texto(motivo, "Motivo", 500, 10))
    if registro.estado != EstadoAsistencia.AUS.value:
        raise ErrorNegocio("Solo se pueden justificar ausencias.")
    if registro.justificaciones.where(Justificacion.estado == EJ.PEND.value).exists():
        raise ErrorNegocio("Ya existe una justificación pendiente para esta ausencia.")
    extension = (nombre_archivo or "").rsplit(".", 1)[-1].lower()
    if extension not in FIRMAS or not contenido.startswith(FIRMAS[extension]):
        raise ErrorNegocio("Adjunte un documento PDF, PNG o JPG válido.")
    if len(contenido) > Configuracion().max_adjunto:
        raise ErrorNegocio("El documento supera los 5 MB.")

    guardado = f"{uuid.uuid4().hex}.{extension}"
    (carpeta_adjuntos() / guardado).write_bytes(contenido)
    justificacion = Justificacion.create(
        registro=registro,
        motivo=motivo,
        documento=guardado,
        nombre_original=nombre_archivo[-191:],
    )
    auditoria.registrar(
        estudiante, "presentar_justificacion", "justificacion", justificacion.id
    )
    return justificacion


def resolver(usuario, justificacion, aprobar, respuesta):
    exigir_permiso(usuario, "validar_justificacion")
    exigir_curso(usuario, justificacion.registro.sesion.curso)
    if justificacion.estado != EJ.PEND.value:
        raise ErrorNegocio("La justificación ya fue resuelta.")
    respuesta = (respuesta or "").strip()[:500]
    if not aprobar:
        respuesta = exigir(validar_motivo(respuesta))
    with database.atomic():
        justificacion.estado = (EJ.APRO if aprobar else EJ.RECH).value
        justificacion.respuesta, justificacion.resuelta_por = respuesta, usuario
        justificacion.save()
        registro = justificacion.registro
        if aprobar and registro.estado != EstadoAsistencia.JUST.value:
            cambiar_estado(
                usuario,
                registro,
                EstadoAsistencia.JUST.value,
                f"Justificación #{justificacion.id} aprobada",
                "aprobar_justificacion",
            )
        else:
            auditoria.registrar(
                usuario,
                "resolver_justificacion",
                "justificacion",
                justificacion.id,
                respuesta,
                nuevo=justificacion.estado,
            )
        notificar(
            registro.inscripcion.estudiante,
            f"Tu justificación #{justificacion.id} fue {justificacion.estado}. {respuesta}",
        )
