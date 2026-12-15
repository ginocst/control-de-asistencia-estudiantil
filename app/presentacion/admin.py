"""Módulo de administración, importación y bitácora."""

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from ..auxiliares.errores import ErrorNegocio
from ..modelos.entidades import (
    Asignatura,
    Auditoria,
    Curso,
    PeriodoAcademico,
    Sede,
    Usuario,
)
from ..modelos.enums import RolUsuario
from ..negocio import administracion, importacion
from .comun import requiere

bp = Blueprint("admin", __name__, url_prefix="/admin")


def _opciones(modelo, *condiciones):
    consulta = modelo.select()
    if condiciones:
        consulta = consulta.where(*condiciones)
    return [
        (str(x.id), str(x) if x.habilitado else f"{x} (inactivo)") for x in consulta
    ]


def campos(entidad):
    """Definición de formularios: (nombre, etiqueta, tipo, opciones)."""
    texto = lambda n, e: (n, e, "text", None)
    sel = lambda n, e, o: (n, e, "select", o)
    return {
        "usuarios": lambda: [
            texto("rut", "RUT"),
            texto("nombre", "Nombre"),
            texto("apellido", "Apellido"),
            ("correo", "Correo", "email", None),
            sel("rol", "Rol", [(r, r) for r in RolUsuario.valores()]),
            texto("carrera", "Carrera (solo estudiantes y coordinadores)"),
            ("clave", "Contraseña (obligatoria al crear; al editar, vacía no cambia)", "password", None),
        ],
        "sedes": lambda: [texto("nombre", "Nombre")],
        "periodos": lambda: [
            texto("nombre", "Nombre"),
            ("fecha_inicio", "Inicio", "date", None),
            ("fecha_fin", "Término", "date", None),
        ],
        "asignaturas": lambda: [
            texto("codigo", "Código"),
            texto("nombre", "Nombre"),
            texto("carrera", "Carrera"),
        ],
        "cursos": lambda: [
            sel("asignatura", "Asignatura", _opciones(Asignatura)),
            texto("seccion", "Sección"),
            sel("sede", "Sede", _opciones(Sede)),
            sel("periodo", "Periodo", _opciones(PeriodoAcademico)),
            sel(
                "docente",
                "Docente",
                _opciones(Usuario, Usuario.rol == RolUsuario.DOC.value),
            ),
            sel(
                "jornada",
                "Jornada",
                [("diurna", "diurna"), ("vespertina", "vespertina")],
            ),
            texto("horario", "Horario"),
        ],
        "inscripciones": lambda: [
            sel("curso", "Curso", _opciones(Curso)),
            sel(
                "estudiante",
                "Estudiante",
                _opciones(Usuario, Usuario.rol == RolUsuario.EST.value),
            ),
        ],
        "reglas": lambda: [
            texto("carrera", "Carrera"),
            sel("periodo", "Periodo", _opciones(PeriodoAcademico)),
            ("porcentaje_minimo", "Porcentaje mínimo", "text", None),
        ],
    }[entidad]()


def _valor(objeto, nombre):
    if objeto is None or nombre == "clave":
        return ""
    valor = objeto.__data__.get(nombre)
    return "" if valor is None else str(valor)


@bp.route("/<entidad>", methods=["GET", "POST"])
@requiere("administrar")
def entidad(entidad):
    if entidad not in administracion.ENTIDADES:
        abort(404)
    modelo = administracion.ENTIDADES[entidad][0]
    editar = request.args.get("editar", type=int)
    objeto = modelo.get_by_id(editar) if editar else None
    if request.method == "POST":
        try:
            if request.form.get("accion") == "alternar":
                administracion.alternar(
                    g.usuario, entidad, request.form.get("id", type=int)
                )
            else:
                administracion.guardar(g.usuario, entidad, request.form, editar)
        except ErrorNegocio as error:
            flash(str(error), "error")
            return redirect(request.full_path)
        flash("Cambios guardados.", "ok")
        return redirect(url_for("admin.entidad", entidad=entidad))
    definicion = campos(entidad)
    visibles = [
        c for c in definicion if c[0] != "clave"
    ]  # El estado tiene su propia columna
    definicion = definicion + [
        ("habilitado", "Estado", "select", [("True", "Activo"), ("False", "Inactivo")])
    ]
    filas = []
    for x in modelo.select().order_by(modelo.id):
        celdas = [
            dict(c[3]).get(_valor(x, c[0]), _valor(x, c[0]))
            if c[3]
            else _valor(x, c[0])
            for c in visibles
        ]
        filas.append((x, celdas))
    return render_template(
        "admin.html",
        entidad=entidad,
        entidades=administracion.ENTIDADES,
        campos=definicion,
        cabeceras=[c[1] for c in visibles],
        filas=filas,
        objeto=objeto,
        valor=_valor,
    )


@bp.route("/importar", methods=["GET", "POST"])
@requiere("importar")
def importar():
    resultado = None
    if request.method == "POST":
        archivo = request.files.get("archivo")
        if not archivo or not archivo.filename:
            raise ErrorNegocio("Seleccione un archivo.")
        resultado = importacion.importar(g.usuario, archivo.filename, archivo.read())
    return render_template(
        "importar.html", resultado=resultado, columnas=importacion.COLUMNAS
    )


@bp.get("/auditoria")
@requiere("ver_auditoria")
def auditoria():
    lista = Auditoria.select().order_by(Auditoria.id.desc()).limit(200)
    return render_template("auditoria.html", lista=lista)
