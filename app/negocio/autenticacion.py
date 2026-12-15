"""Autenticación, bloqueo por intentos fallidos y contraseñas con hash."""

from datetime import datetime, timedelta

from werkzeug.security import check_password_hash, generate_password_hash

from ..auxiliares.errores import ErrorNegocio, exigir
from ..auxiliares.validaciones import validar_clave
from ..config import Configuracion
from ..modelos.entidades import Usuario
from .auditoria import auditoria

MENSAJE_GENERICO = "Correo o contraseña incorrectos, o cuenta temporalmente bloqueada."
# Contraseña falsa para comparar cuando el correo no existe. Así la respuesta tarda lo mismo
# y nadie puede averiguar qué correos están registrados midiendo el tiempo.
_HASH_RELLENO = generate_password_hash("relleno-sin-uso")


def crear_hash(clave):
    return generate_password_hash(exigir(validar_clave(clave)))


def autenticar(correo, clave, ip=""):
    config = Configuracion()
    usuario = Usuario.get_or_none(Usuario.correo == (correo or "").strip().lower())
    ahora = datetime.now()
    bloqueado = bool(
        usuario and usuario.bloqueado_hasta and usuario.bloqueado_hasta > ahora
    )
    clave_ok = check_password_hash(
        usuario.clave_hash if usuario else _HASH_RELLENO, clave or ""
    )

    if usuario and usuario.habilitado and not bloqueado and clave_ok:
        usuario.intentos_fallidos, usuario.bloqueado_hasta = 0, None
        usuario.save()
        auditoria.registrar(usuario, "login_ok", ip=ip)
        return usuario

    if usuario and not bloqueado:
        usuario.intentos_fallidos += 1
        if usuario.intentos_fallidos >= config.max_intentos:
            usuario.bloqueado_hasta = ahora + timedelta(minutes=config.minutos_bloqueo)
            usuario.intentos_fallidos = 0
        usuario.save()
    auditoria.registrar(usuario, "login_fallido", ip=ip)
    raise ErrorNegocio(MENSAJE_GENERICO)


def cambiar_clave(usuario, actual, nueva):
    if not check_password_hash(usuario.clave_hash, actual or ""):
        raise ErrorNegocio("La contraseña actual no es correcta.")
    usuario.clave_hash = crear_hash(nueva or "")
    usuario.save()
    auditoria.registrar(usuario, "cambio_clave", "usuario", usuario.id)
