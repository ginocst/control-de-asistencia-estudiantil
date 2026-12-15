"""Servicio de auditoría (patrón Singleton)."""

import logging

from ..modelos.entidades import Auditoria


class ServicioAuditoria:
    _instancia = None

    def __new__(cls):
        if cls._instancia is None:
            cls._instancia = super().__new__(cls)
            cls._instancia.log = logging.getLogger("auditoria")
        return cls._instancia

    def registrar(
        self,
        usuario,
        accion,
        entidad="",
        entidad_id=None,
        motivo="",
        anterior="",
        nuevo="",
        ip="",
    ):
        """Nunca recibe contraseñas ni contenido de documentos."""
        Auditoria.create(
            usuario=usuario,
            accion=accion,
            entidad=entidad,
            entidad_id=entidad_id,
            motivo=motivo,
            valor_anterior=str(anterior),
            valor_nuevo=str(nuevo),
            ip=ip,
        )
        self.log.info(
            "accion=%s usuario=%s entidad=%s:%s",
            accion,
            getattr(usuario, "id", None),
            entidad,
            entidad_id,
        )


auditoria = ServicioAuditoria()
