# Control de Asistencia Estudiantil

## Prototipo funcional del sistema.

## Ejecutar

```bash
# Primero crear y activar el entorno virtual (venv)
pip install -r requirements.txt
python run.py --demo  # datos ficticios; muestra dónde quedan las credenciales
python run.py # http://127.0.0.1:5000
python run.py --https # https con certificado autofirmado
python -m pytest  # 42 pruebas
```

Para MySQL, copiar `.env.example` a `.env` y completar los datos.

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
