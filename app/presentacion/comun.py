from functools import wraps

from flask import abort, g, redirect, request, url_for

from ..auxiliares.errores import AccesoDenegado
from ..negocio.permisos import puede


def requiere(*permisos):
    """Exige sesión iniciada y, si se indican, al menos uno de los permisos."""

    def decorar(vista):
        @wraps(vista)
        def envuelta(*args, **kwargs):
            if g.usuario is None:
                if request.blueprint == "api":
                    abort(401)
                return redirect(url_for("auth.login"))
            if permisos and not any(puede(g.usuario, p) for p in permisos):
                raise AccesoDenegado(", ".join(permisos))
            return vista(*args, **kwargs)

        return envuelta

    return decorar
