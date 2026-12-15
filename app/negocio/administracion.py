"""Administración de usuarios, cursos, sedes, periodos, asignaturas, inscripciones y reglas."""

from peewee import IntegrityError

from ..auxiliares.errores import ErrorNegocio, exigir
from ..auxiliares.validaciones import (
    validar_correo,
    validar_fecha,
    validar_porcentaje,
    validar_rol,
    validar_texto,
)
from ..datos.conexion import database
from ..modelos.entidades import (
    Asignatura,
    Curso,
    Inscripcion,
    PeriodoAcademico,
    ReglaAsistencia,
    Sede,
    Usuario,
)
from ..modelos.enums import RolUsuario
from .auditoria import auditoria
from .autenticacion import crear_hash
from .importacion import normalizar_rut
from .permisos import exigir_permiso
from .reglas import reevaluar_curso_set


def _referencia(modelo, valor, nombre, actual=None, campo=None):
    objeto = (
        modelo.get_or_none(modelo.id == int(valor)) if str(valor).isdigit() else None
    )
    if objeto is None:
        raise ErrorNegocio(f"{nombre}: seleccione un valor válido.")
    # Un elemento inactivo se conserva donde ya estaba, pero no se puede asignar de nuevo.
    if not objeto.habilitado and (
        actual is None or actual.__data__.get(campo) != objeto.id
    ):
        raise ErrorNegocio(f"{nombre}: el elemento seleccionado está inactivo.")
    return objeto


def _texto(datos, campo, maximo=100):
    return exigir(
        validar_texto(datos.get(campo), campo.replace("_", " ").capitalize(), maximo)
    )


def _usuario(datos, actual):
    valores = {
        "rut": normalizar_rut(datos.get("rut")),
        "nombre": _texto(datos, "nombre", 25),
        "apellido": _texto(datos, "apellido", 25),
        "correo": exigir(validar_correo(datos.get("correo", "").strip().lower())),
        "rol": exigir(validar_rol(datos.get("rol", ""))),
        "carrera": datos.get("carrera", "").strip()[:100] or None,
    }
    if valores["rol"] == RolUsuario.COOR.value and not valores["carrera"]:
        raise ErrorNegocio("El coordinador debe tener una carrera asignada.")
    if datos.get("clave"):
        valores["clave_hash"] = crear_hash(datos["clave"])
        valores["intentos_fallidos"], valores["bloqueado_hasta"] = 0, None
    elif actual is None:
        raise ErrorNegocio("La contraseña es obligatoria para un usuario nuevo.")
    return valores


def _periodo(datos, actual):
    inicio = exigir(validar_fecha(datos.get("fecha_inicio"))).date()
    fin = exigir(validar_fecha(datos.get("fecha_fin"))).date()
    if fin <= inicio:
        raise ErrorNegocio("La fecha de término debe ser posterior al inicio.")
    return {
        "nombre": _texto(datos, "nombre", 20),
        "fecha_inicio": inicio,
        "fecha_fin": fin,
    }


def _curso(datos, actual):
    docente = _referencia(
        Usuario, datos.get("docente", ""), "Docente", actual, "docente"
    )
    if docente.rol != RolUsuario.DOC.value:
        raise ErrorNegocio("El usuario seleccionado no es docente.")
    jornada = datos.get("jornada", "")
    if jornada not in ("diurna", "vespertina"):
        raise ErrorNegocio("Jornada inválida.")
    return {
        "asignatura": _referencia(
            Asignatura, datos.get("asignatura", ""), "Asignatura", actual, "asignatura"
        ),
        "seccion": _texto(datos, "seccion", 20),
        "sede": _referencia(Sede, datos.get("sede", ""), "Sede", actual, "sede"),
        "periodo": _referencia(
            PeriodoAcademico, datos.get("periodo", ""), "Periodo", actual, "periodo"
        ),
        "docente": docente,
        "jornada": jornada,
        "horario": datos.get("horario", "").strip()[:80],
    }


def _regla(datos, actual):
    porcentaje = exigir_porcentaje(datos.get("porcentaje_minimo", ""))
    return {
        "carrera": _texto(datos, "carrera"),
        "periodo": _referencia(
            PeriodoAcademico, datos.get("periodo", ""), "Periodo", actual, "periodo"
        ),
        "porcentaje_minimo": porcentaje,
    }


def exigir_porcentaje(texto):
    valor, mensaje = validar_porcentaje(texto)
    if valor is None:  # 0 es un porcentaje válido
        raise ErrorNegocio(mensaje)
    return valor


def _inscripcion(datos, actual):
    estudiante = _referencia(
        Usuario, datos.get("estudiante", ""), "Estudiante", actual, "estudiante"
    )
    if estudiante.rol != RolUsuario.EST.value:
        raise ErrorNegocio("Solo se pueden inscribir estudiantes.")
    return {
        "curso": _referencia(Curso, datos.get("curso", ""), "Curso", actual, "curso"),
        "estudiante": estudiante,
    }


ENTIDADES = {
    "usuarios": (Usuario, _usuario),
    "sedes": (Sede, lambda d, a: {"nombre": _texto(d, "nombre", 80)}),
    "periodos": (PeriodoAcademico, _periodo),
    "asignaturas": (
        Asignatura,
        lambda d, a: {
            "codigo": _texto(d, "codigo", 20),
            "nombre": _texto(d, "nombre", 120),
            "carrera": _texto(d, "carrera"),
        },
    ),
    "cursos": (Curso, _curso),
    "inscripciones": (Inscripcion, _inscripcion),
    "reglas": (ReglaAsistencia, _regla),
}


def _resumen(valores):
    return "; ".join(f"{k}={v}" for k, v in valores.items() if k != "clave_hash")


def _aplicar_reglas(entidad, objeto):
    if entidad == "reglas":
        cursos = (
            Curso.select()
            .join(Asignatura)
            .where(
                Asignatura.carrera == objeto.carrera, Curso.periodo == objeto.periodo
            )
        )
        reevaluar_curso_set(cursos)


def guardar(admin, entidad, datos, objeto_id=None):
    exigir_permiso(admin, "administrar")
    modelo, construir = ENTIDADES[entidad]
    actual = modelo.get_by_id(objeto_id) if objeto_id else None
    valores = construir(datos, actual)
    estado = datos.get("habilitado", "")  # Si el campo no llega, el estado no cambia
    if estado:
        if estado not in ("True", "False"):
            raise ErrorNegocio("Estado inválido.")
        valores["habilitado"] = estado == "True"
        if (
            entidad == "usuarios"
            and actual
            and actual.id == admin.id
            and not valores["habilitado"]
        ):
            raise ErrorNegocio("No puede desactivar su propia cuenta.")
    if (
        entidad == "usuarios"
        and actual
        and actual.id == admin.id
        and valores["rol"] != admin.rol
    ):
        raise ErrorNegocio("No puede cambiar su propio rol.")
    anterior = _resumen({k: getattr(actual, k) for k in valores}) if actual else ""
    try:
        with database.atomic():
            if actual:
                for campo, valor in valores.items():
                    setattr(actual, campo, valor)
                actual.save()
                objeto = actual
            else:
                objeto = modelo.create(**valores)
            auditoria.registrar(
                admin,
                "editar" if actual else "crear",
                entidad,
                objeto.id,
                anterior=anterior,
                nuevo=_resumen(valores),
            )
            _aplicar_reglas(entidad, objeto)
    except IntegrityError as error:
        raise ErrorNegocio("Ya existe un elemento con esos datos.") from error
    return objeto


def alternar(admin, entidad, objeto_id):
    """Desactivación lógica: no se borra historial."""
    exigir_permiso(admin, "administrar")
    objeto = ENTIDADES[entidad][0].get_by_id(objeto_id)
    if entidad == "usuarios" and objeto.id == admin.id:
        raise ErrorNegocio("No puede desactivar su propia cuenta.")
    with database.atomic():
        objeto.habilitado = not objeto.habilitado
        objeto.save()
        auditoria.registrar(
            admin, "activar" if objeto.habilitado else "desactivar", entidad, objeto.id
        )
        _aplicar_reglas(entidad, objeto)
