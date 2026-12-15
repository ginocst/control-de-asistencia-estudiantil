"""Datos ficticios de demostración."""

import random
from datetime import date, datetime, timedelta

from ..modelos.entidades import (
    Asignatura,
    Curso,
    Inscripcion,
    PeriodoAcademico,
    ReglaAsistencia,
    Sede,
    Usuario,
)
from ..modelos.enums import RolUsuario as R
from ..negocio import asistencia, justificaciones, reclamos
from ..negocio.autenticacion import crear_hash

CARRERA = "Analista Programador"


# alias interno -> (nombre, apellido, correo). Personas ficticias.
CUENTAS = {
    "admin": ("Andrea", "Soto", "andrea.soto@live.cl"),
    "docente": ("Diego", "Muñoz", "diego.munoz@live.cl"),
    "docente2": ("Daniela", "Rojas", "daniela.rojas@live.cl"),
    "coordinacion": ("Marcela", "Pérez", "marcela.perez@live.cl"),
    "secretaria": ("Sofía", "Vargas", "sofia.vargas@live.cl"),
    "direccion": ("Darío", "Silva", "dario.silva@live.cl"),
    "estudiante1": ("Carla", "Espinoza", "carla.espinoza@live.cl"),
    "estudiante2": ("Bruno", "Bravo", "bruno.bravo@live.cl"),
    "estudiante3": ("Camila", "Castro", "camila.castro@live.cl"),
    "estudiante4": ("Franco", "Díaz", "franco.diaz@live.cl"),
    "estudiante5": ("Gabriela", "Araya", "gabriela.araya@live.cl"),
    "estudiante6": ("Hugo", "Fuentes", "hugo.fuentes@live.cl"),
    "estudiante7": ("Isidora", "González", "isidora.gonzalez@live.cl"),
    "estudiante8": ("Joaquín", "Herrera", "joaquin.herrera@live.cl"),
}


def _rut(numero):
    suma = sum(int(d) * (2 + i % 6) for i, d in enumerate(reversed(str(numero))))
    resto = 11 - suma % 11
    return f"{numero}-{'0' if resto == 11 else 'k' if resto == 10 else resto}"


def poblar(clave, hoy=None):
    """Crea la demo completa. `clave` es la contraseña inicial de todas las cuentas."""
    hoy = hoy or date.today()
    azar = random.Random(7)
    clave_hash = crear_hash(clave)
    contador = iter(range(10_000_001, 10_000_999))

    def usuario(alias, rol, carrera=None):
        nombre, apellido, correo = CUENTAS[alias]
        return Usuario.create(
            rut=_rut(next(contador)),
            nombre=nombre,
            apellido=apellido,
            correo=correo,
            rol=rol.value,
            carrera=carrera,
            clave_hash=clave_hash,
        )

    usuario("admin", R.ADM)
    docente = usuario("docente", R.DOC)
    docente2 = usuario("docente2", R.DOC)
    usuario("coordinacion", R.COOR, CARRERA)
    secretaria = usuario("secretaria", R.SEC)
    usuario("direccion", R.DIR)
    estudiantes = [usuario(f"estudiante{i}", R.EST, CARRERA) for i in range(1, 9)]

    centro = Sede.create(nombre="Sede Centro")
    norte = Sede.create(nombre="Sede Norte")
    periodo = PeriodoAcademico.create(
        nombre=f"{hoy.year}-2",
        fecha_inicio=hoy - timedelta(days=130),
        fecha_fin=hoy + timedelta(days=60),
    )
    ReglaAsistencia.create(carrera=CARRERA, periodo=periodo, porcentaje_minimo=75)
    cursos = []
    for codigo, nombre, sede, prof, jornada in (
        ("TI401", "Ingeniería de Software", centro, docente, "diurna"),
        ("TI402", "Programación Back End", norte, docente, "vespertina"),
        ("TI403", "Base de Datos", centro, docente2, "diurna"),
    ):
        asignatura = Asignatura.create(codigo=codigo, nombre=nombre, carrera=CARRERA)
        cursos.append(
            Curso.create(
                asignatura=asignatura,
                seccion="AP-N4",
                sede=sede,
                periodo=periodo,
                docente=prof,
                jornada=jornada,
                horario="Lunes 08:30-10:00",
            )
        )
    for curso in cursos:
        inscritos = [Inscripcion.create(curso=curso, estudiante=e) for e in estudiantes]
        for semana in range(8, 0, -1):
            fecha = datetime.combine(hoy - timedelta(weeks=semana), datetime.min.time())
            estados = {}
            for posicion, ins in enumerate(inscritos):
                probabilidad = {1: 0.55, 5: 0.4}.get(posicion, 0.07)
                estados[ins.id] = (
                    "ausente" if azar.random() < probabilidad else "presente"
                )
            estados[inscritos[0].id] = "ausente" if semana == 2 else "presente"
            modalidad = ("presencial", "presencial", "hibrida", "virtual")[semana % 4]
            asistencia.registrar_sesion(
                curso.docente,
                curso,
                fecha.replace(hour=8, minute=30).strftime("%Y-%m-%dT%H:%M"),
                modalidad,
                estados,
            )

    # Una justificación y un reclamo pendientes para la demostración
    def ausencia(estudiante):
        for ins in estudiante.inscripciones:
            for registro in ins.registros:
                if registro.estado == "ausente":
                    yield registro

    primera = next(ausencia(estudiantes[1]))
    justificaciones.presentar(
        estudiantes[1],
        primera,
        "Reposo médico por cuadro gripal.",
        "certificado.pdf",
        b"%PDF-1.4\n% documento de prueba\n%%EOF\n",
    )
    reclamos.presentar(
        estudiantes[5],
        next(ausencia(estudiantes[5])),
        "Asistí a la clase, el registro está equivocado.",
    )
    return secretaria
