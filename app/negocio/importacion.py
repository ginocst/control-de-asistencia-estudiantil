"""Importación de estudiantes, cursos, horarios e inscripciones."""

import secrets

from peewee import IntegrityError
from werkzeug.security import generate_password_hash

from ..auxiliares.errores import ErrorNegocio, exigir
from ..auxiliares.validaciones import validar_correo, validar_rut, validar_texto
from ..datos.conexion import database
from ..modelos.entidades import (
    Asignatura,
    Curso,
    Inscripcion,
    PeriodoAcademico,
    Sede,
    Usuario,
)
from ..modelos.enums import RolUsuario
from .auditoria import auditoria
from .integracion import adaptador_para
from .permisos import exigir_permiso

COLUMNAS = [
    "rut",
    "nombre",
    "apellido",
    "correo",
    "codigo_asignatura",
    "seccion",
    "sede",
    "periodo",
    "horario",
]


def normalizar_rut(rut):
    limpio = exigir(validar_rut((rut or "").strip())).replace(".", "").lower()
    return limpio


def _procesar(fila):
    fila = {k: str(v or "").strip() for k, v in fila.items() if k}
    rut = normalizar_rut(fila.get("rut"))
    nombre = exigir(validar_texto(fila.get("nombre"), "Nombre", 25))
    apellido = exigir(validar_texto(fila.get("apellido"), "Apellido", 25))
    correo = exigir(validar_correo(fila.get("correo", "").lower()))
    asignatura = Asignatura.get_or_none(
        Asignatura.codigo == fila.get("codigo_asignatura")
    )
    sede = Sede.get_or_none(Sede.nombre == fila.get("sede"))
    periodo = PeriodoAcademico.get_or_none(
        PeriodoAcademico.nombre == fila.get("periodo")
    )
    if not (asignatura and sede and periodo):
        raise ErrorNegocio("Asignatura, sede o periodo inexistente.")
    curso = Curso.get_or_none(
        Curso.asignatura == asignatura,
        Curso.sede == sede,
        Curso.periodo == periodo,
        Curso.seccion == fila.get("seccion"),
    )
    if not curso:
        raise ErrorNegocio(
            "El curso no existe; debe crearlo el administrador con su docente."
        )
    if not curso.vigente:
        raise ErrorNegocio("El curso está inactivo.")

    estudiante = Usuario.get_or_none(Usuario.rut == rut)
    if estudiante is None:
        # Cuenta sin contraseña conocida: el administrador debe asignar una.
        estudiante = Usuario.create(
            rut=rut,
            nombre=nombre,
            apellido=apellido,
            correo=correo,
            rol=RolUsuario.EST.value,
            carrera=asignatura.carrera,
            clave_hash=generate_password_hash(secrets.token_urlsafe(32)),
        )
    elif estudiante.rol != RolUsuario.EST.value or estudiante.correo != correo:
        raise ErrorNegocio("El RUT ya existe con otro correo o rol.")
    elif not estudiante.habilitado:
        raise ErrorNegocio("El estudiante está inactivo.")
    if Inscripcion.get_or_none(
        Inscripcion.curso == curso, Inscripcion.estudiante == estudiante
    ):
        raise ErrorNegocio("Registro duplicado: la inscripción ya existe.")
    Inscripcion.create(curso=curso, estudiante=estudiante)
    if fila.get("horario"):
        curso.horario = fila["horario"][:80]
        curso.save()


def importar(usuario, nombre_archivo, contenido):
    exigir_permiso(usuario, "importar")
    adaptador = adaptador_para(nombre_archivo or "")
    if adaptador is None:
        raise ErrorNegocio("Solo se aceptan archivos CSV o JSON.")
    try:
        filas = adaptador.leer(contenido)
    except (ValueError, UnicodeDecodeError) as error:
        raise ErrorNegocio("El archivo no tiene un formato legible (UTF-8).") from error
    if not filas or not set(COLUMNAS[:8]) <= set(filas[0]):
        raise ErrorNegocio("Faltan columnas: " + ", ".join(COLUMNAS[:8]))
    if len(filas) > 5000:
        raise ErrorNegocio("Máximo 5000 filas por importación.")

    cargados, errores = 0, []
    for numero, fila in enumerate(filas, start=2):
        try:
            with database.atomic():
                _procesar(fila)
            cargados += 1
        except ErrorNegocio as error:
            errores.append((numero, str(error)))
        except IntegrityError:
            errores.append((numero, "Dato duplicado (RUT o correo)."))
    auditoria.registrar(
        usuario, "importar", nuevo=f"{cargados} cargados, {len(errores)} rechazados"
    )
    return cargados, errores
