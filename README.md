# Control de Asistencia Estudiantil

## Prototipo funcional del sistema

## Ejecución

```bash
# Crear y activar entorno virtual (venv)
#Linus: python3 -m venv .venv && source .venv/bin/activate   # Windows: python -m venv .venv y .venv\Scripts\activate
pip install -r requirements.txt
python run.py --demo  # datos de prueba; muestra dónde quedan las credenciales
python run.py # http://127.0.0.1:5000
python run.py --https # https con certificado autofirmado
python -m pytest  # 42 pruebas pasando
```

Para probar el sistema, ejecutar primero `python run.py --demo` (una sola vez) y luego `python run.py`.
El correo y la contraseña de cada cuenta de prueba quedan en `instancia/credenciales_demo.txt`.
La contraseña se genera al azar en cada instalación, por eso no viene en el repositorio.

Para MySQL/MariaDB, copiar `.env.example` a `.env` y completar los datos.

## Estructura

```
app/
  presentacion/  vistas web y API          plantillas/ static/
  negocio/       reglas, servicios y patrones de diseño
  modelos/       entidades y enumeraciones
  datos/         conexión y datos de demostración
  auxiliares/    validaciones y errores
tests/           pruebas funcionales y de seguridad
datos_ejemplo/   nómina para probar la importación
```
