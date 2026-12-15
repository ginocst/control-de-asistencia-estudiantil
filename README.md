# Control de Asistencia Estudiantil — Grupo 1

Prototipo funcional de la Evaluación 4 (Ingeniería de Software, AP-N4-C2).

**Integrantes:** Cristian Aravena M. · José Fica M. · Bastián González M.
**Docente:** Erick Bailey Rebolledo

| Entregable | Ubicación |
|---|---|
| Documento de arquitectura | [docs/arquitectura/](docs/arquitectura/) |
| Evidencias del prototipo | [docs/evidencias/](docs/evidencias/) |
| Entregas anteriores | [docs/entregas-anteriores/](docs/entregas-anteriores/) |

## Ejecutar

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run.py --demo     # datos ficticios; muestra dónde quedan las credenciales
python run.py            # http://127.0.0.1:5000
python run.py --https    # https con certificado autofirmado
python -m pytest         # 42 pruebas
```

Para MariaDB, copiar `.env.example` a `.env` y completar los datos.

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
docs/
  arquitectura/          documento de arquitectura (Word) y diagramas (draw.io y PNG)
  evidencias/            documento de evidencias (Word) y reportes exportados
  entregas-anteriores/   unidad 2 (informe) y unidad 3 (pruebas)
```

`instancia/` (base de datos, adjuntos, clave secreta y credenciales) y `.env` no se versionan.
