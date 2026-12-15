"""Patrón Observer: la asistencia publica eventos y los interesados reaccionan."""

from ..modelos.entidades import Notificacion, Usuario
from ..modelos.enums import EstadoAsistencia, RolUsuario
from . import reglas


class Sujeto:
    def __init__(self):
        self._observadores = []

    def suscribir(self, observador):
        self._observadores.append(observador)

    def publicar(self, registro):
        for observador in self._observadores:
            observador.actualizar(registro)


def notificar(usuario, mensaje):
    Notificacion.create(usuario=usuario, mensaje=mensaje[:255])


def coordinadores(carrera):
    return Usuario.select().where(
        Usuario.rol == RolUsuario.COOR.value,
        Usuario.carrera == carrera,
        Usuario.habilitado == True,
    )


class ObservadorAusencia:
    """Avisa al estudiante cuando queda ausente."""

    def actualizar(self, registro):
        if registro.estado == EstadoAsistencia.AUS.value:
            sesion = registro.sesion
            notificar(
                registro.inscripcion.estudiante,
                f"Se registró una ausencia en {sesion.curso} el {sesion.fecha:%d-%m-%Y}.",
            )


class ObservadorRiesgo:
    """Emite la alerta cuando la asistencia baja del mínimo y la cierra al recuperarse."""

    def actualizar(self, registro):
        reglas.evaluar_riesgo(registro.inscripcion, notificar, coordinadores)


asistencia_registrada = Sujeto()
asistencia_registrada.suscribir(ObservadorAusencia())
asistencia_registrada.suscribir(ObservadorRiesgo())
