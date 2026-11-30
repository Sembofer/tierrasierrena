import sqlite3, tempfile, unittest
from pathlib import Path
from app import create_app
from app.auth import new_csrf_token, set_password
from app.db import init_db

NOW = "2026-11-29T12:00:00+00:00"


class PromotionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.media = root / "media"; self.media.mkdir()
        (self.media / "flyer.png").write_bytes(b"png")
        self.db = root / "promotions.db"
        init_db(self.db); conn = sqlite3.connect(self.db); set_password(conn, "s3cr3t"); conn.close()
        self.app = create_app(overrides={"DB_PATH": str(self.db), "MEDIA_ROOT": str(self.media),
                                         "SESSION_SECRET": "test-secret"})
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session.update(csrf_token=new_csrf_token(), admin=True)

    def tearDown(self): self.tmp.cleanup()

    def _post(self, path, data=None):
        data = dict(data or {})
        with self.client.session_transaction() as session: data["csrf_token"] = session["csrf_token"]
        return self.client.post(path, data=data)

    def _sql(self, sql, args=()):
        conn = sqlite3.connect(self.db)
        try:
            rows = conn.execute(sql, args).fetchall()
            if not sql.upper().startswith("SELECT"): conn.commit()
            return rows
        finally: conn.close()

    def _insert(self, pid, title, valid_from=None, valid_until=None, active=1, sort=0, image=None):
        self._sql("INSERT INTO promotions(id,title,body,image_path,valid_from,valid_until,active,sort_order,created_at,updated_at)"
                  " VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (pid, title, "Promo " + pid, image, valid_from, valid_until, active, sort, NOW, NOW))

    def _form(self, **extra):
        form = {"title": "Promo de la sierra", "body": "Dos por uno", "image": "flyer.png",
                "valid_from": "2020-01-01T00:00:00+00:00", "valid_until": "2030-12-31T23:59:59+00:00",
                "sort_order": "2", "active": "1"}
        form.update(extra)
        return form

    def test_create_update_delete_and_public_sort_order(self):
        response = self._post("/admin/promotions", self._form())
        self.assertEqual(response.status_code, 302)
        row = self._sql("SELECT title,image_path,valid_from,valid_until,sort_order FROM promotions")[0]
        self.assertEqual(row, ("Promo de la sierra", "flyer.png", "2020-01-01T00:00:00+00:00",
                               "2030-12-31T23:59:59+00:00", 2))
        self._insert("p0", "Primero", sort=0)
        body = self.client.get("/promotions").get_data(as_text=True)
        self.assertLess(body.index("Primero"), body.index("Promo de la sierra"))
        pid = self._sql("SELECT id FROM promotions WHERE title='Promo de la sierra'")[0][0]
        self.assertEqual(self._post(f"/admin/promotions/{pid}", self._form(title="Promo editada")).status_code, 302)
        self.assertIn("Promo editada", self.client.get("/promotions").get_data(as_text=True))
        self.assertEqual(self._post(f"/admin/promotions/{pid}/delete").status_code, 302)
        self.assertNotIn("Promo editada", self.client.get("/promotions").get_data(as_text=True))
        self.assertEqual(self._sql("SELECT id FROM promotions"), [("p0",)])

    def test_expired_future_and_inactive_hidden_without_deletion(self):
        self._insert("past", "Promo vencida", valid_until="2020-12-31T00:00:00+00:00")
        self._insert("future", "Promo futura", valid_from="2030-01-01T00:00:00+00:00")
        self._insert("off", "Promo desactivada", active=0)
        self._insert("now", "Promo vigente", valid_from="2020-01-01T00:00:00+00:00",
                     valid_until="2030-12-31T23:59:59+00:00")
        body = self.client.get("/promotions").get_data(as_text=True)
        self.assertIn("Promo vigente", body)
        for hidden in ("Promo vencida", "Promo futura", "Promo desactivada"):
            self.assertNotIn(hidden, body)
        self.assertEqual(len(self._sql("SELECT id FROM promotions")), 4)

    def test_public_image_and_spanish_autoescaped_copy(self):
        self._insert("p1", "<script>alert(1)</script>", image="flyer.png")
        body = self.client.get("/promotions").get_data(as_text=True)
        self.assertIn('lang="es-MX"', body)
        self.assertIn("Promociones", body)
        self.assertIn("/media/flyer.png", body)
        self.assertNotIn("<script>alert(1)</script>", body)
        self.assertIn("&lt;script&gt;", body)
        image = self.client.get("/media/flyer.png")
        self.assertEqual(image.status_code, 200)
        self.assertEqual(image.data, b"png")
        self.assertEqual(image.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(self.client.get("/media/..%2f..%2fconfig.yaml").status_code, 404)

    def test_admin_posts_require_login_and_csrf_and_routes_survive(self):
        anonymous = self.app.test_client()
        self.assertEqual(anonymous.post("/admin/promotions", data=self._form()).status_code, 302)
        self.assertEqual(self.client.post("/admin/promotions", data=self._form()).status_code, 400)
        self.assertEqual(self._sql("SELECT id FROM promotions"), [])
        for path, code in (("/", 200), ("/calendar", 200), ("/admin/login", 200),
                           ("/watch/nope", 404), ("/v/nope", 404)):
            self.assertEqual(self.client.get(path).status_code, code)
