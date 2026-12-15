"""Patrón Adapter: plataformas de clases virtuales y archivos del sistema académico."""

import csv
import io
import json


class AdaptadorCSV:
    def leer(self, contenido):
        texto = contenido.decode("utf-8-sig")
        separador = ";" if texto.split("\n", 1)[0].count(";") else ","
        return [
            dict(fila)
            for fila in csv.DictReader(io.StringIO(texto), delimiter=separador)
        ]


class AdaptadorJSON:
    def leer(self, contenido):
        datos = json.loads(contenido.decode("utf-8-sig"))
        if not isinstance(datos, list) or not all(isinstance(f, dict) for f in datos):
            raise ValueError("Se esperaba una lista de objetos.")
        return datos


def adaptador_para(nombre_archivo):
    extension = nombre_archivo.rsplit(".", 1)[-1].lower()
    adaptadores = {"csv": AdaptadorCSV, "json": AdaptadorJSON}
    return adaptadores[extension]() if extension in adaptadores else None


class PlataformaVirtualSimulada:
    """Sustituto del proveedor real (Teams, Zoom, Meet): no hay conexión externa en el prototipo."""

    def crear_reunion(self, curso_id, fecha):
        return f"https://aula.example.invalid/{curso_id}-{fecha:%Y%m%d%H%M}"
