"""Valores permitidos. Se mantienen los nombres definidos en la unidad 3."""
from enum import Enum


class _Texto(str, Enum):
    def __str__(self):
        return self.value

    @classmethod
    def valores(cls):
        return [m.value for m in cls]


class RolUsuario(_Texto):
    EST = "estudiante"
    DOC = "docente"
    COOR = "coordinador"
    SEC = "secretaria"
    DIR = "directivo"
    ADM = "administrador"


class Modalidad(_Texto):
    PRES = "presencial"
    HIB = "hibrida"
    VIRT = "virtual"


class EstadoAsistencia(_Texto):
    PRES = "presente"
    AUS = "ausente"
    JUST = "justificado"


class EstadoJustificacion(_Texto):
    PEND = "pendiente"
    APRO = "aprobada"
    RECH = "rechazada"


class EstadoReclamo(_Texto):
    PEND = "pendiente"
    ACEP = "aceptado"
    RECH = "rechazado"
