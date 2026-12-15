class ErrorNegocio(Exception):
    """Error esperado: su mensaje puede mostrarse al usuario."""


class AccesoDenegado(Exception):
    """El usuario no tiene permiso sobre el recurso."""


def exigir(resultado):
    """Convierte la tupla (valor, mensaje) de los validadores en valor o ErrorNegocio."""
    valor, mensaje = resultado
    if valor is None or valor == "":
        raise ErrorNegocio(mensaje)
    return valor
