"""Patrón Factory: creación de sesiones según su modalidad."""

from ..auxiliares.errores import exigir
from ..auxiliares.validaciones import validar_modalidad
from ..modelos.entidades import Sesion
from ..modelos.enums import Modalidad
from .integracion import PlataformaVirtualSimulada


class SesionPresencial:
    modalidad = Modalidad.PRES

    def enlace(self, curso, fecha):
        return ""


class SesionVirtual:
    modalidad = Modalidad.VIRT
    plataforma = PlataformaVirtualSimulada()

    def enlace(self, curso, fecha):
        return self.plataforma.crear_reunion(curso.id, fecha)


class SesionHibrida(SesionVirtual):
    modalidad = Modalidad.HIB


class FabricaSesiones:
    tipos = {  # noqa: RUF012
        t.modalidad.value: t for t in (SesionPresencial, SesionVirtual, SesionHibrida)
    }

    @classmethod
    def crear(cls, curso, modalidad, fecha):
        modalidad = exigir(validar_modalidad(modalidad or ""))
        tipo = cls.tipos[modalidad]()
        return Sesion.create(
            curso=curso,
            fecha=fecha,
            modalidad=modalidad,
            enlace=tipo.enlace(curso, fecha),
        )
