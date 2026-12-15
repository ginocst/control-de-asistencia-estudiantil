"""Pruebas funcionales: verifican que cada función del sistema cumpla lo esperado."""

import io
import json
from datetime import datetime, timedelta

from openpyxl import load_workbook

from app.auxiliares.errores import ErrorNegocio
from app.modelos.entidades import (
    Alerta,
    Auditoria,
    Curso,
    Inscripcion,
    Justificacion,
    Notificacion,
    Reclamo,
    RegistroAsistencia,
    ReglaAsistencia,
    Sesion,
)
from app.negocio import administracion, asistencia, importacion, reglas, reportes

from .base import Base, adjunto


class TestCriterios(Base):
    def curso(self, codigo="TI401"):
        return next(c for c in Curso.select() if c.asignatura.codigo == codigo)

    def ausencia(self, alias):
        return (
            RegistroAsistencia.select()
            .join(Inscripcion)
            .where(
                Inscripcion.estudiante == self.u(alias),
                RegistroAsistencia.estado == "ausente",
            )
            .first()
        )

    def lista(self, curso, estado="presente", modalidad="virtual"):
        datos = {
            "fecha": (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
            "modalidad": modalidad,
        }
        datos.update({f"estado_{i.id}": estado for i in curso.inscripciones})
        return datos

    def test_ca01_login_valido_e_invalido(self):
        self.assertEqual(self.entrar("docente").status_code, 302)
        self.cliente.post("/logout")
        self.assertEqual(self.entrar("docente", "incorrecta").status_code, 401)
        self.assertTrue(
            Auditoria.select().where(Auditoria.accion == "login_fallido").exists()
        )

    def test_ca02_ca03_docente_pasa_lista_con_modalidad(self):
        self.entrar("docente")
        curso = self.curso()
        antes = Sesion.select().count()
        r = self.cliente.post(f"/cursos/{curso.id}/asistencia", data=self.lista(curso))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Sesion.select().count(), antes + 1)
        sesion = Sesion.select().order_by(Sesion.id.desc()).first()
        self.assertEqual(sesion.modalidad, "virtual")
        self.assertIn("example.invalid", sesion.enlace)
        self.assertEqual(sesion.registros.count(), 8)

    def test_ca02_estado_invalido_no_guarda_nada(self):
        curso = self.curso()
        estados = {i.id: "presente" for i in curso.inscripciones}
        estados[next(iter(estados))] = "atrasado"
        antes = RegistroAsistencia.select().count()
        with self.assertRaises(ErrorNegocio):
            asistencia.registrar_sesion(
                self.u("docente"),
                curso,
                datetime.now().strftime("%Y-%m-%dT%H:%M"),
                "presencial",
                estados,
            )
        self.assertEqual(RegistroAsistencia.select().count(), antes)

    def test_ca04_correccion_exige_motivo_y_audita(self):
        self.entrar("docente")
        registro = self.ausencia("estudiante2")
        url = f"/registros/{registro.id}/corregir"
        if registro.sesion.curso.docente_id != self.u("docente").id:
            self.entrar("coordinacion")
        self.cliente.post(url, data={"estado": "presente", "motivo": "  "})
        self.assertEqual(RegistroAsistencia.get_by_id(registro.id).estado, "ausente")
        self.cliente.post(url, data={"estado": "presente", "motivo": "Error al marcar"})
        self.assertEqual(RegistroAsistencia.get_by_id(registro.id).estado, "presente")
        entrada = Auditoria.get(
            Auditoria.entidad == "registro", Auditoria.entidad_id == registro.id
        )
        self.assertEqual(
            (entrada.valor_anterior, entrada.valor_nuevo, entrada.motivo),
            ("ausente", "presente", "Error al marcar"),
        )

    def test_ca05_estudiante_ve_solo_lo_suyo(self):
        self.entrar("estudiante1")
        propia = self.u("estudiante1").inscripciones[0]
        ajena = self.u("estudiante2").inscripciones[0]
        self.assertEqual(
            self.cliente.get(f"/mi-asistencia/{propia.id}").status_code, 200
        )
        self.assertEqual(
            self.cliente.get(f"/mi-asistencia/{ajena.id}").status_code, 403
        )

    def test_ca06_justificacion_aprobada_cambia_registro(self):
        j = Justificacion.select().first()
        self.assertEqual(j.estado, "pendiente")
        self.entrar("secretaria")
        self.cliente.post(f"/justificaciones/{j.id}", data={"decision": "aprobar"})
        self.assertEqual(Justificacion.get_by_id(j.id).estado, "aprobada")
        self.assertEqual(
            RegistroAsistencia.get_by_id(j.registro_id).estado, "justificado"
        )
        self.assertTrue(
            Notificacion.select()
            .where(
                Notificacion.usuario == j.registro.inscripcion.estudiante,
                Notificacion.mensaje.contains("aprobada"),
            )
            .exists()
        )

    def test_ca06_rechazo_exige_motivo(self):
        j = Justificacion.select().first()
        self.entrar("secretaria")
        self.cliente.post(
            f"/justificaciones/{j.id}", data={"decision": "rechazar", "respuesta": ""}
        )
        self.assertEqual(Justificacion.get_by_id(j.id).estado, "pendiente")

    def test_ca06_documento_falso_rechazado(self):
        self.entrar("estudiante6")
        registro = self.ausencia("estudiante6")
        antes = Justificacion.select().count()
        self.cliente.post(
            f"/mi-asistencia/registro/{registro.id}/justificar",
            data={
                "motivo": "Motivo suficientemente largo",
                "documento": adjunto("virus.pdf", b"MZ ejecutable"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(Justificacion.select().count(), antes)

    def test_ca07_ca08_alerta_al_bajar_del_minimo(self):
        curso = self.curso()
        inscripcion = Inscripcion.get(
            Inscripcion.curso == curso, Inscripcion.estudiante == self.u("estudiante1")
        )
        self.assertFalse(reglas.resumen(inscripcion)["en_riesgo"])
        for dias in range(1, 6):
            fecha = (datetime.now() - timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M")
            asistencia.registrar_sesion(
                curso.docente,
                curso,
                fecha,
                "presencial",
                {i.id: "ausente" for i in curso.inscripciones},
            )
        self.assertTrue(reglas.resumen(inscripcion)["en_riesgo"])
        alerta = Alerta.get(Alerta.inscripcion == inscripcion)
        self.assertIn("marcela.perez@live.cl", alerta.destinatarios)
        self.assertEqual(
            Alerta.select().where(Alerta.inscripcion == inscripcion).count(), 1
        )

    def test_ca09_filtros_y_exportacion(self):
        secretaria = self.u("secretaria")
        curso = self.curso()
        filas = reportes.generar(secretaria, {"curso": str(curso.id)})
        self.assertEqual(len(filas), 8)
        virtuales = reportes.generar(
            secretaria, {"curso": str(curso.id), "modalidad": "virtual"}
        )
        self.assertLess(virtuales[0][6], filas[0][6])
        hoja = load_workbook(io.BytesIO(reportes.a_excel(filas))).active
        self.assertEqual(hoja.max_row, 9)
        self.assertTrue(reportes.a_pdf(filas).startswith(b"%PDF"))

    def test_ca09_sin_inyeccion_de_formulas(self):
        datos = reportes.a_excel([["=1+1"] + [""] * 12])
        self.assertEqual(load_workbook(io.BytesIO(datos)).active["A2"].value, "'=1+1")

    def test_ca10_panel(self):
        self.entrar("direccion")
        self.assertIn("Sede Norte", self.cliente.get("/panel").get_data(as_text=True))
        datos = self.cliente.get("/api/v1/indicadores").get_json()
        self.assertEqual(len(datos["sede"]), 2)

    def test_ca11_importacion_con_resumen_de_errores(self):
        with open("datos_ejemplo/nomina.csv", "rb") as archivo:
            cargados, errores = importacion.importar(
                self.u("admin"), "nomina.csv", archivo.read()
            )
        self.assertEqual(cargados, 2)
        self.assertEqual([n for n, _ in errores], [4, 5])

    def test_ca11_json_ilegible(self):
        with self.assertRaises(ErrorNegocio):
            importacion.importar(
                self.u("admin"), "x.json", json.dumps({"a": 1}).encode()
            )

    def test_ca12_reclamo_aceptado(self):
        # Una asistencia marcada como presente no se puede reclamar, ni escribiendo la dirección.
        self.entrar("estudiante1")
        presente = (
            RegistroAsistencia.select()
            .join(Inscripcion)
            .where(
                Inscripcion.estudiante == self.u("estudiante1"),
                RegistroAsistencia.estado == "presente",
            )
            .first()
        )
        url = f"/mi-asistencia/registro/{presente.id}/reclamar"
        antes = Reclamo.select().count()
        self.assertEqual(self.cliente.get(url).status_code, 302)
        self.cliente.post(url, data={"descripcion": "Reclamo que no corresponde"})
        self.assertEqual(Reclamo.select().count(), antes)
        reclamo = Reclamo.select().first()
        self.entrar("secretaria")
        self.cliente.post(
            f"/reclamos/{reclamo.id}",
            data={
                "decision": "aceptar",
                "respuesta": "Verificado con la lista firmada",
                "nuevo_estado": "presente",
            },
        )
        self.assertEqual(Reclamo.get_by_id(reclamo.id).estado, "aceptado")
        self.assertEqual(
            RegistroAsistencia.get_by_id(reclamo.registro_id).estado, "presente"
        )

    def test_ca13_administracion_y_cambio_de_minimo(self):
        admin = self.u("admin")
        regla = ReglaAsistencia.get()
        administracion.guardar(
            admin,
            "reglas",
            {
                "carrera": regla.carrera,
                "periodo": str(regla.periodo_id),
                "porcentaje_minimo": "100",
            },
            regla.id,
        )
        self.assertEqual(reglas.minimo_para(self.curso()), 100)
        self.assertGreater(Alerta.select().where(Alerta.activa == True).count(), 8)
        self.assertTrue(
            Auditoria.select().where(Auditoria.entidad == "reglas").exists()
        )
        sede = administracion.guardar(admin, "sedes", {"nombre": "Sede Sur"})
        administracion.alternar(admin, "sedes", sede.id)
        self.assertFalse(type(sede).get_by_id(sede.id).habilitado)

    def test_todas_las_paginas_responden(self):
        paginas = {
            "docente": [
                "/cursos",
                "/cursos/1",
                "/cursos/1/asistencia",
                "/sesiones/1",
                "/notificaciones",
            ],
            "estudiante2": [
                "/mi-asistencia",
                "/mi-asistencia/solicitudes",
                "/cuenta",
                "/api/v1/mi-asistencia",
            ],
            "coordinacion": ["/alertas", "/justificaciones", "/reportes"],
            "secretaria": [
                "/reclamos",
                "/justificaciones",
                "/reportes",
                "/reportes/exportar.pdf",
                "/reportes/exportar.xlsx",
            ],
            "direccion": ["/panel", "/reportes"],
            "admin": [f"/admin/{e}" for e in administracion.ENTIDADES]
            + [f"/admin/{e}?editar=1" for e in administracion.ENTIDADES]
            + ["/admin/importar", "/admin/auditoria"],
        }
        for alias, urls in paginas.items():
            self.entrar(alias)
            for url in urls:
                with self.subTest(alias=alias, url=url):
                    self.assertEqual(self.cliente.get(url).status_code, 200)

    def test_estado_inactivo_desde_edicion(self):
        estudiante, curso = self.u("estudiante1"), self.curso()
        datos = {
            "rut": estudiante.rut,
            "nombre": estudiante.nombre,
            "apellido": estudiante.apellido,
            "correo": estudiante.correo,
            "rol": estudiante.rol,
            "carrera": estudiante.carrera,
            "habilitado": "False",
        }
        self.entrar("admin")
        self.cliente.post(f"/admin/usuarios?editar={estudiante.id}", data=datos)
        self.assertFalse(self.u("estudiante1").habilitado)
        self.assertNotIn(
            estudiante.id, [i.estudiante_id for i in asistencia.nomina(curso)]
        )
        self.assertEqual(self.entrar("estudiante1").status_code, 401)

    def test_no_puede_desactivarse_a_si_mismo(self):
        admin = self.u("admin")
        datos = {
            "rut": admin.rut,
            "nombre": admin.nombre,
            "apellido": admin.apellido,
            "correo": admin.correo,
            "rol": admin.rol,
            "habilitado": "False",
        }
        with self.assertRaises(ErrorNegocio):
            administracion.guardar(admin, "usuarios", datos, admin.id)
        self.assertTrue(self.u("admin").habilitado)

    def test_curso_inactivo_no_admite_asistencia(self):
        admin, curso = self.u("admin"), self.curso()
        administracion.alternar(admin, "cursos", curso.id)
        curso = type(curso).get_by_id(curso.id)
        with self.assertRaises(ErrorNegocio):
            asistencia.registrar_sesion(
                curso.docente,
                curso,
                datetime.now().strftime("%Y-%m-%dT%H:%M"),
                "presencial",
                {},
            )
        self.entrar("docente")
        self.assertNotIn(
            "Pasar lista",
            self.cliente.get(f"/cursos/{curso.id}").get_data(as_text=True),
        )
        with self.assertRaises(ErrorNegocio):
            administracion.guardar(
                admin,
                "inscripciones",
                {"curso": str(curso.id), "estudiante": str(self.u("estudiante1").id)},
            )
