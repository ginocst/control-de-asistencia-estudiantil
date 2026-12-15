"""Pruebas de la validación de los datos de entrada."""

import unittest
from decimal import Decimal

from app.auxiliares import validaciones as v
from app.negocio.reglas import calcular_porcentaje_asistencia, esta_en_riesgo


class TestValidaciones(unittest.TestCase):
    def test_correo_usuario(self):
        self.assertEqual(v.validar_correo("ana@inacap.cl")[0], "ana@inacap.cl")
        self.assertEqual(v.validar_correo("ana@")[0], "")

    def test_rol_usuario(self):
        self.assertEqual(v.validar_rol("Docente")[0], "docente")
        self.assertEqual(v.validar_rol("invitado")[0], "")

    def test_modalidad_sesion(self):
        for valor in ("presencial", "hibrida", "virtual", " Virtual "):
            self.assertTrue(v.validar_modalidad(valor)[0])
        for valor in ("", "remota"):
            self.assertEqual(v.validar_modalidad(valor)[0], "")

    def test_estado_asistencia(self):
        for valor in ("presente", "ausente", "justificado"):
            self.assertEqual(v.validar_estado_asistencia(valor)[0], valor)
        self.assertEqual(v.validar_estado_asistencia("atrasado")[0], "")

    def test_texto_obligatorio_y_largo(self):
        self.assertEqual(v.validar_texto("  hola ", "Motivo", 10)[0], "hola")
        self.assertEqual(v.validar_texto("   ", "Motivo", 10)[0], "")
        self.assertEqual(v.validar_texto("x" * 11, "Motivo", 10)[0], "")

    def test_porcentaje_entre_0_y_100(self):
        for valor in ("75.5", "0", "100"):
            self.assertIsNotNone(v.validar_porcentaje(valor)[0])
        for valor in ("", "-1", "100.1", "abc", "NaN"):
            self.assertIsNone(v.validar_porcentaje(valor)[0])

    def test_calcular_porcentaje_asistencia(self):
        self.assertEqual(calcular_porcentaje_asistencia(15, 20), Decimal("75.00"))
        self.assertEqual(calcular_porcentaje_asistencia(0, 0), Decimal("0.00"))

    def test_estudiante_en_riesgo_bajo_minimo(self):
        self.assertTrue(esta_en_riesgo("74.99", "75"))
        self.assertFalse(esta_en_riesgo("75", "75"))

    def test_rut(self):
        self.assertTrue(v.validar_rut("12.345.678-5")[0])
        self.assertEqual(v.validar_rut("12.345.678-9")[0], "")

    def test_clave_segura(self):
        self.assertTrue(v.validar_clave("ClaveSegura123")[0])
        for clave in (
            "corta1A",
            "sinmayusculas123",
            "SINMINUSCULAS123",
            "SinNumerosAqui",
        ):
            self.assertEqual(v.validar_clave(clave)[0], "")
