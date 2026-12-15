"""Configuración central (patrón Singleton)."""

import secrets
from pathlib import Path

from decouple import Config, RepositoryEmpty, RepositoryEnv

RAIZ = Path(__file__).resolve().parent.parent


class Configuracion:
    """Única instancia que lee .env y entrega los parámetros del sistema."""

    _instancia = None

    def __new__(cls):
        if cls._instancia is None:
            cls._instancia = super().__new__(cls)
            cls._instancia._cargar()
        return cls._instancia

    def _cargar(self):
        archivo = RAIZ / ".env"
        env = Config(
            RepositoryEnv(str(archivo)) if archivo.exists() else RepositoryEmpty()
        )
        self.instancia = Path(env("INSTANCE_DIR", default=str(RAIZ / "instancia")))
        self.db_engine = env("DB_ENGINE", default="sqlite")
        self.db_name = env("DB_NAME", default="asistencia")
        self.db_host = env("DB_HOST", default="localhost")
        self.db_port = env("DB_PORT", default=3306, cast=int)
        self.db_user = env("DB_USER", default="")
        self.db_password = env("DB_PASSWORD", default="")
        self.cookie_secure = env("COOKIE_SECURE", default=False, cast=bool)
        self.secret_key = env("SECRET_KEY", default="") or self._clave_local()
        # Parámetros de seguridad
        self.max_intentos = 5
        self.minutos_bloqueo = 15
        self.minutos_sesion = 30
        self.max_adjunto = 5 * 1024 * 1024

    def _clave_local(self):
        """Genera una clave aleatoria persistente; nunca hay una clave escrita en el código."""
        self.instancia.mkdir(parents=True, exist_ok=True)
        ruta = self.instancia / "secret_key"
        if not ruta.exists():
            ruta.touch(mode=0o600)
            ruta.write_text(secrets.token_hex(32))
        return ruta.read_text()
