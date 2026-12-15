"""Control de acceso: matriz de permisos por rol y alcance sobre los datos (denegar por defecto)."""

from ..auxiliares.errores import AccesoDenegado
from ..modelos.entidades import Asignatura, Curso, Inscripcion
from ..modelos.enums import RolUsuario as R

PERMISOS = {
    "registrar_asistencia": {R.DOC},
    "corregir_registro": {R.DOC, R.COOR, R.SEC},
    "ver_curso": {R.DOC, R.COOR, R.SEC},
    "consultar_mi_asistencia": {R.EST},
    "presentar_justificacion": {R.EST},
    "validar_justificacion": {R.SEC, R.COOR},
    "presentar_reclamo": {R.EST},
    "gestionar_reclamo": {R.SEC},
    "ver_alertas": {R.COOR},
    "generar_reportes": {R.COOR, R.SEC, R.DIR},
    "ver_panel": {R.DIR},
    "administrar": {R.ADM},
    "importar": {R.ADM},
    "ver_auditoria": {R.ADM},
}


def puede(usuario, permiso):
    return usuario is not None and R(usuario.rol) in PERMISOS.get(permiso, set())


def exigir_permiso(usuario, permiso):
    if not puede(usuario, permiso):
        raise AccesoDenegado(permiso)


def cursos_visibles(usuario):
    """Docente: sus cursos. Coordinador: los de su carrera. Secretaría y directivo: todos."""
    consulta = Curso.select(Curso).join(Asignatura)
    rol = R(usuario.rol)
    if rol == R.DOC:
        return consulta.where(Curso.docente == usuario)
    if rol == R.COOR:
        return consulta.where(Asignatura.carrera == usuario.carrera)
    if rol in (R.SEC, R.DIR, R.ADM):
        return consulta
    return consulta.join_from(Curso, Inscripcion).where(
        Inscripcion.estudiante == usuario
    )


def exigir_curso(usuario, curso):
    if not cursos_visibles(usuario).where(Curso.id == curso.id).exists():
        raise AccesoDenegado("curso")


def exigir_registro_propio(usuario, registro):
    if registro.inscripcion.estudiante_id != usuario.id:
        raise AccesoDenegado("registro")
