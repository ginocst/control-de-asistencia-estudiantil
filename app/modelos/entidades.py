"""Modelos de datos: cada clase corresponde a una tabla de la base de datos."""

from datetime import datetime

from peewee import (
    AutoField,
    BooleanField,
    CharField,
    DateField,
    DateTimeField,
    DecimalField,
    ForeignKeyField,
    IntegerField,
    Model,
    TextField,
)

from ..datos.conexion import database
from .enums import (
    EstadoAsistencia,
    EstadoJustificacion,
    EstadoReclamo,
    Modalidad,
    RolUsuario,
)


class ModeloBase(Model):
    class Meta:
        database = database


class Sede(ModeloBase):
    id = AutoField()
    nombre = CharField(max_length=80, unique=True)
    habilitado = BooleanField(default=True)

    def __str__(self):
        return self.nombre


class Usuario(ModeloBase):
    """Todos los tipos de usuario comparten tabla y se distinguen por la columna rol."""

    id = AutoField()
    rut = CharField(max_length=12, unique=True)
    nombre = CharField(max_length=25)
    apellido = CharField(max_length=25)
    correo = CharField(max_length=191, unique=True)
    rol = CharField(max_length=20, default=RolUsuario.EST.value)
    clave_hash = CharField(max_length=255)
    carrera = CharField(max_length=100, null=True)
    habilitado = BooleanField(default=True)
    intentos_fallidos = IntegerField(default=0)
    bloqueado_hasta = DateTimeField(null=True)

    def __str__(self):
        return f"{self.apellido}, {self.nombre}"


class PeriodoAcademico(ModeloBase):
    id = AutoField()
    nombre = CharField(max_length=20, unique=True)
    fecha_inicio = DateField()
    fecha_fin = DateField()
    habilitado = BooleanField(default=True)

    def __str__(self):
        return self.nombre


class Asignatura(ModeloBase):
    id = AutoField()
    codigo = CharField(max_length=20, unique=True)
    nombre = CharField(max_length=120)
    carrera = CharField(max_length=100)
    habilitado = BooleanField(default=True)

    def __str__(self):
        return f"{self.codigo} {self.nombre}"


class ReglaAsistencia(ModeloBase):
    id = AutoField()
    carrera = CharField(max_length=100)
    periodo = ForeignKeyField(PeriodoAcademico, backref="reglas")
    porcentaje_minimo = DecimalField(max_digits=5, decimal_places=2, default=75)
    habilitado = BooleanField(default=True)

    class Meta:
        indexes = ((("carrera", "periodo"), True),)


class Curso(ModeloBase):
    id = AutoField()
    asignatura = ForeignKeyField(Asignatura, backref="cursos")
    seccion = CharField(max_length=20)
    sede = ForeignKeyField(Sede, backref="cursos")
    periodo = ForeignKeyField(PeriodoAcademico, backref="cursos")
    docente = ForeignKeyField(Usuario, backref="cursos")
    jornada = CharField(max_length=20, default="diurna")
    horario = CharField(max_length=80, default="")
    habilitado = BooleanField(default=True)

    class Meta:
        indexes = ((("asignatura", "seccion", "periodo", "sede"), True),)

    @property
    def vigente(self):
        """Un curso opera solo si él y lo que lo compone están activos."""
        return all(
            (
                self.habilitado,
                self.asignatura.habilitado,
                self.sede.habilitado,
                self.periodo.habilitado,
            )
        )

    def __str__(self):
        return f"{self.asignatura.codigo}-{self.seccion} {self.asignatura.nombre}"


class Inscripcion(ModeloBase):
    id = AutoField()
    curso = ForeignKeyField(Curso, backref="inscripciones")
    estudiante = ForeignKeyField(Usuario, backref="inscripciones")
    habilitado = BooleanField(default=True)

    class Meta:
        indexes = ((("curso", "estudiante"), True),)


class Sesion(ModeloBase):
    id = AutoField()
    curso = ForeignKeyField(Curso, backref="sesiones")
    fecha = DateTimeField()
    modalidad = CharField(max_length=15, default=Modalidad.PRES.value)
    enlace = CharField(max_length=255, default="")


class RegistroAsistencia(ModeloBase):
    id = AutoField()
    sesion = ForeignKeyField(Sesion, backref="registros")
    inscripcion = ForeignKeyField(Inscripcion, backref="registros")
    estado = CharField(max_length=15, default=EstadoAsistencia.PRES.value)
    fecha_registro = DateTimeField(default=datetime.now)

    class Meta:
        indexes = ((("sesion", "inscripcion"), True),)


class Justificacion(ModeloBase):
    id = AutoField()
    registro = ForeignKeyField(RegistroAsistencia, backref="justificaciones")
    motivo = TextField()
    documento = CharField(max_length=80)
    nombre_original = CharField(max_length=191)
    estado = CharField(max_length=15, default=EstadoJustificacion.PEND.value)
    respuesta = TextField(default="")
    resuelta_por = ForeignKeyField(Usuario, null=True)
    fecha = DateTimeField(default=datetime.now)


class Reclamo(ModeloBase):
    id = AutoField()
    registro = ForeignKeyField(RegistroAsistencia, backref="reclamos")
    descripcion = TextField()
    estado = CharField(max_length=15, default=EstadoReclamo.PEND.value)
    respuesta = TextField(default="")
    resuelto_por = ForeignKeyField(Usuario, null=True)
    fecha = DateTimeField(default=datetime.now)


class Alerta(ModeloBase):
    id = AutoField()
    inscripcion = ForeignKeyField(Inscripcion, backref="alertas")
    porcentaje = DecimalField(max_digits=5, decimal_places=2)
    destinatarios = TextField()
    activa = BooleanField(default=True)
    fecha = DateTimeField(default=datetime.now)


class Notificacion(ModeloBase):
    id = AutoField()
    usuario = ForeignKeyField(Usuario, backref="notificaciones")
    mensaje = CharField(max_length=255)
    leida = BooleanField(default=False)
    fecha = DateTimeField(default=datetime.now)


class Auditoria(ModeloBase):
    """Bitácora de solo inserción: la aplicación no ofrece editarla ni borrarla."""

    id = AutoField()
    usuario = ForeignKeyField(Usuario, null=True)
    accion = CharField(max_length=40)
    entidad = CharField(max_length=40, default="")
    entidad_id = IntegerField(null=True)
    motivo = TextField(default="")
    valor_anterior = TextField(default="")
    valor_nuevo = TextField(default="")
    ip = CharField(max_length=45, default="")
    fecha = DateTimeField(default=datetime.now)


TABLAS = [
    Sede,
    Usuario,
    PeriodoAcademico,
    Asignatura,
    ReglaAsistencia,
    Curso,
    Inscripcion,
    Sesion,
    RegistroAsistencia,
    Justificacion,
    Reclamo,
    Alerta,
    Notificacion,
    Auditoria,
]
