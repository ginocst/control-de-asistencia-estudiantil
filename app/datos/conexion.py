"""Conexión a la base de datos: SQLite (por defecto) o MariaDB/MySQL."""

from peewee import DatabaseProxy, MySQLDatabase, SqliteDatabase

database = DatabaseProxy()


def inicializar(config, ruta_sqlite=None):
    if config.db_engine == "mariadb" and ruta_sqlite is None:
        db = MySQLDatabase(
            config.db_name,
            host=config.db_host,
            port=config.db_port,
            user=config.db_user,
            password=config.db_password,
            charset="utf8mb4",
        )
    else:
        ruta = ruta_sqlite or config.instancia / "asistencia.sqlite3"
        config.instancia.mkdir(parents=True, exist_ok=True)
        db = SqliteDatabase(
            str(ruta), pragmas={"foreign_keys": 1, "journal_mode": "wal"}
        )
    database.initialize(db)
    return database
