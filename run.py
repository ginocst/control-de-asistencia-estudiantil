"""Punto de entrada.

  python run.py --demo     carga datos ficticios (solo si la base está vacía)
  python run.py            inicia en http://127.0.0.1:5000
  python run.py --https    inicia con HTTPS (certificado autofirmado)
"""
import argparse
import secrets

from app import create_app
from app.config import Configuracion


def cargar_demo(app):
    from app.datos.conexion import database
    from app.datos.semilla import poblar
    from app.modelos.entidades import Usuario

    database.connect(reuse_if_open=True)
    if Usuario.select().exists():
        print("La base ya tiene datos; no se modificó.")
        return
    # Contraseña aleatoria por instalación: no hay credenciales escritas en el repositorio.
    clave = "Demo-" + secrets.token_urlsafe(9) + "7a"
    with database.atomic():
        poblar(clave)
    ruta = Configuracion().instancia / "credenciales_demo.txt"
    ruta.touch(mode=0o600)
    ruta.write_text("Cuentas de demostración (todas con la misma contraseña)\n"
                    f"Contraseña: {clave}\n\n" + "\n".join(
                        f"{u.rol:14} {u.correo}" for u in Usuario.select()) + "\n")
    print(f"Datos cargados. Credenciales en: {ruta}")


def main():
    argumentos = argparse.ArgumentParser(description=__doc__,
                                         formatter_class=argparse.RawDescriptionHelpFormatter)
    argumentos.add_argument("--demo", action="store_true")
    argumentos.add_argument("--https", action="store_true")
    argumentos.add_argument("--puerto", type=int, default=5000)
    opciones = argumentos.parse_args()

    if opciones.https:
        Configuracion().cookie_secure = True
    app = create_app()
    if opciones.demo:
        cargar_demo(app)
        return
    # Solo escucha en el equipo local y con el depurador desactivado.
    app.run(host="127.0.0.1", port=opciones.puerto, debug=False,
            ssl_context="adhoc" if opciones.https else None)


if __name__ == "__main__":
    main()
