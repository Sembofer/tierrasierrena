import sqlite3, tempfile, unittest
from pathlib import Path
from app import create_app
from app.auth import new_csrf_token, set_password
from app.db import init_db

NOW = "2026-11-29T12:00:00+00:00"


class CalendarTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "calendar.db"
        init_db(self.db)
        connection = sqlite3.connect(self.db); set_password(connection, "s3cr3t"); connection.close()
        self.app = create_app(overrides={"DB_PATH": str(self.db), "SESSION_SECRET": "test-secret",
                                         "WHATSAPP_NUMBER": "5215551234567"})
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
        connection = sqlite3.connect(self.db)
        try:
            cursor = connection.execute(sql, args)
            rows = cursor.fetchall()
            if not sql.upper().startswith("SELECT"): connection.commit()
            return rows
        finally: connection.close()

    def _insert(self, event_id, title, status):
        self._sql("INSERT INTO events(id,title,starts_at,status,created_at,updated_at) VALUES (?,?,?,?,?,?)",
                  (event_id, title, "2026-12-15T20:00", status, NOW, NOW))

    def test_admin_post_requires_login_and_csrf_and_routes_survive(self):
        anonymous = self.app.test_client()
        self.assertEqual(anonymous.post("/admin/events", data={"title": "x"}).status_code, 302)
        self.assertEqual(self.client.post("/admin/events", data={"title": "x"}).status_code, 400)
        self.assertEqual(self._sql("SELECT id FROM events"), [])
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/admin/login").status_code, 200)
        self.assertEqual(self.client.get("/v/does-not-exist").status_code, 404)

    def test_create_publish_and_public_visibility(self):
        response = self._post("/admin/events", {"title": "Festival de la sierra",
                                                "starts_at": "2026-12-15T20:00", "status": "draft"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self._sql("SELECT status FROM events")[0][0], "draft")
        self.assertNotIn("Festival de la sierra", self.client.get("/calendar").get_data(as_text=True))
        event_id = self._sql("SELECT id FROM events")[0][0]
        self.assertEqual(self._post(f"/admin/events/{event_id}/publish").status_code, 302)
        self.assertEqual(self._sql("SELECT status FROM events")[0][0], "published")
        body = self.client.get("/calendar").get_data(as_text=True)
        self.assertIn("Festival de la sierra", body)
        self.assertIn("wa.me/5215551234567", body)

    def test_update_and_delete_event(self):
        self._insert("e1", "Concierto", "draft")
        response = self._post("/admin/events/e1", {"title": "Concierto actualizado",
                                                   "starts_at": "2026-12-16T20:00", "status": "draft"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self._sql("SELECT title, starts_at FROM events")[0],
                         ("Concierto actualizado", "2026-12-16T20:00"))
        self.assertEqual(self._post("/admin/events/e1/delete").status_code, 302)
        self.assertEqual(self._sql("SELECT id FROM events"), [])

    def test_draft_hidden_and_titles_autoescaped(self):
        self._insert("e1", "<script>alert(1)</script>", "draft")
        self.assertNotIn("<script>", self.client.get("/calendar").get_data(as_text=True))
        self._post("/admin/events/e1/publish")
        body = self.client.get("/calendar").get_data(as_text=True)
        self.assertNotIn("<script>alert(1)</script>", body)
        self.assertIn("&lt;script&gt;", body)
