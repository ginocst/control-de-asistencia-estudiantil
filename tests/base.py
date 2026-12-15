import io
import os
import shutil
import tempfile
import unittest
from pathlib import Path

TEMPORAL = tempfile.mkdtemp(prefix="asistencia-test-")
os.environ["INSTANCE_DIR"] = TEMPORAL
os.environ["DB_ENGINE"] = os.environ.get("TEST_DB_ENGINE", "sqlite")

from app import create_app  # noqa: E402
from app.config import Configuracion  # noqa: E402
from app.datos.conexion import database  # noqa: E402
from app.datos.semilla import CUENTAS, poblar  # noqa: E402
from app.modelos.entidades import TABLAS, Usuario  # noqa: E402

CLAVE = "ClaveDePrueba123"


class Base(unittest.TestCase):
    """Cada prueba parte con una base nueva y los datos de demostración."""
    csrf = False

    def setUp(self):
        ruta = None if Configuracion().db_engine == "mariadb" else Path(TEMPORAL) / "test.sqlite3"
        self.app = create_app(ruta_sqlite=ruta, pruebas=True)
        self.app.config["WTF_CSRF_ENABLED"] = self.csrf
        database.connect(reuse_if_open=True)
        database.drop_tables(TABLAS, safe=True)
        database.create_tables(TABLAS)
        with database.atomic():
            poblar(CLAVE)
        self.cliente = self.app.test_client()

    def tearDown(self):
        database.close()

    def u(self, alias):
        return Usuario.get(Usuario.correo == CUENTAS[alias][2])

    def entrar(self, alias, clave=CLAVE):
        return self.cliente.post("/login", data={"correo": CUENTAS[alias][2], "clave": clave})


def adjunto(nombre, contenido):
    return (io.BytesIO(contenido), nombre)
