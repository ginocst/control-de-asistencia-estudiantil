"""Controles alineados con OWASP Top 10."""

from datetime import datetime

from app.modelos.entidades import Auditoria, Curso, Justificacion, Usuario

from .base import CLAVE, Base


class TestSeguridad(Base):
    def test_anonimo_es_redirigido(self):
        self.assertIn("/login", self.cliente.get("/reportes").location)
        self.assertEqual(self.cliente.get("/api/v1/indicadores").status_code, 401)

    def test_roles_sin_permiso(self):
        for alias, url in (
            ("estudiante1", "/reportes"),
            ("docente", "/admin/usuarios"),
            ("secretaria", "/panel"),
            ("direccion", "/admin/auditoria"),
            ("admin", "/reclamos"),
        ):
            self.entrar(alias)
            with self.subTest(alias=alias, url=url):
                self.assertEqual(self.cliente.get(url).status_code, 403)
        self.assertTrue(
            Auditoria.select().where(Auditoria.accion == "acceso_denegado").exists()
        )

    def test_docente_no_accede_a_curso_ajeno(self):
        ajeno = Curso.get(Curso.docente == self.u("docente2"))
        self.entrar("docente")
        self.assertEqual(self.cliente.get(f"/cursos/{ajeno.id}").status_code, 403)

    def test_documento_de_otro_estudiante(self):
        j = Justificacion.select().first()
        self.entrar("estudiante1")
        self.assertEqual(
            self.cliente.get(f"/justificaciones/{j.id}/documento").status_code, 403
        )

    def test_contrasenas_con_hash(self):
        for u in Usuario.select():
            self.assertNotIn(CLAVE, u.clave_hash)
            self.assertTrue(u.clave_hash.startswith(("scrypt:", "pbkdf2:")))

    def test_bloqueo_tras_cinco_intentos(self):
        for _ in range(5):
            self.entrar("docente", "mala")
        self.assertGreater(self.u("docente").bloqueado_hasta, datetime.now())
        self.assertEqual(self.entrar("docente").status_code, 401)

    def test_inyeccion_sql_en_login(self):
        r = self.cliente.post(
            "/login", data={"correo": "' OR 1=1 --", "clave": "' OR '1'='1"}
        )
        self.assertEqual(r.status_code, 401)

    def test_xss_se_escapa(self):
        self.u("estudiante2")
        Justificacion.update(motivo="<script>alert(1)</script>").execute()
        self.entrar("secretaria")
        html = self.cliente.get("/justificaciones").get_data(as_text=True)
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;", html)

    def test_cabeceras_y_cookie(self):
        r = self.entrar("docente")
        cookie = r.headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)
        r = self.cliente.get("/")
        self.assertIn("default-src 'none'", r.headers["Content-Security-Policy"])
        self.assertEqual(r.headers["X-Frame-Options"], "DENY")
        self.assertEqual(r.headers["Cache-Control"], "no-store")

    def test_cambio_de_clave_invalida_otras_sesiones(self):
        self.entrar("docente")
        otra = self.app.test_client()
        otra.post("/login", data={"correo": "diego.munoz@live.cl", "clave": CLAVE})
        self.cliente.post(
            "/cuenta", data={"actual": CLAVE, "nueva": "OtraClaveSegura9"}
        )
        self.assertEqual(self.cliente.get("/cursos").status_code, 200)
        self.assertEqual(otra.get("/cursos").status_code, 302)

    def test_error_no_expone_detalles(self):
        self.app.add_url_rule("/falla", "falla", lambda: 1 / 0)
        self.app.config["PROPAGATE_EXCEPTIONS"] = False
        with self.assertLogs(self.app.logger, "ERROR"):
            r = self.cliente.get("/falla")
        self.assertEqual(r.status_code, 500)
        self.assertNotIn("ZeroDivision", r.get_data(as_text=True))


class TestCSRF(Base):
    csrf = True

    def test_post_sin_token_es_rechazado(self):
        r = self.entrar("docente")
        self.assertEqual(r.status_code, 400)
