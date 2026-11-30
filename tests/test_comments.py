import sqlite3, tempfile, unittest
from pathlib import Path
from app import create_app
from app.auth import new_csrf_token, set_password
from app.db import init_db

NOW = "2026-11-29T12:00:00+00:00"


class CommentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "comments.db"
        init_db(self.db); conn = sqlite3.connect(self.db); set_password(conn, "s3cr3t"); conn.close()
        self.app = create_app(overrides={"DB_PATH": str(self.db), "SESSION_SECRET": "test-secret"})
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

    def _insert(self, cid, body, status="pending"):
        self._sql("INSERT INTO comments(id,author_name,body,moderation_status,created_at) VALUES (?,'Ana',?,?,?)",
                  (cid, body, status, NOW))

    def test_submission_pending_then_approved_is_public(self):
        self.assertIn('name="csrf_token"', self.client.get("/guestbook").get_data(as_text=True))
        response = self._post("/guestbook", {"author_name": "Luis", "body": "Excelente concierto"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self._sql("SELECT moderation_status FROM comments")[0][0], "pending")
        self.assertNotIn("Excelente concierto", self.client.get("/guestbook").get_data(as_text=True))
        cid = self._sql("SELECT id FROM comments")[0][0]
        self.assertEqual(self._post(f"/admin/comments/{cid}/approve").status_code, 302)
        self.assertEqual(self._sql("SELECT moderation_status FROM comments")[0][0], "approved")
        self.assertIn("Excelente concierto", self.client.get("/guestbook").get_data(as_text=True))

    def test_rejected_comment_stays_hidden(self):
        self._insert("c1", "Comentario rechazado")
        self.assertEqual(self._post("/admin/comments/c1/reject").status_code, 302)
        self.assertEqual(self._sql("SELECT moderation_status FROM comments")[0][0], "rejected")
        self.assertNotIn("Comentario rechazado", self.client.get("/guestbook").get_data(as_text=True))
        self.assertIn("Comentario rechazado", self.client.get("/admin/comments").get_data(as_text=True))

    def test_state_changes_require_csrf_and_admin_login(self):
        anonymous = self.app.test_client()
        self.assertEqual(anonymous.post("/admin/comments/c1/approve", data={}).status_code, 302)
        self.assertEqual(self.client.post("/admin/comments/c1/approve", data={}).status_code, 400)
        self.assertEqual(self.client.post("/guestbook", data={"author_name": "Ana", "body": "Hola"}).status_code, 400)
        self.assertEqual(self._sql("SELECT id FROM comments"), [])

    def test_spanish_copy_and_autoescaped_text(self):
        self._insert("c1", "<script>alert(1)</script>", "approved")
        body = self.client.get("/guestbook").get_data(as_text=True)
        self.assertIn('lang="es-MX"', body)
        self.assertIn("Libro de visitas", body)
        self.assertNotIn("<script>alert(1)</script>", body)
        self.assertIn("&lt;script&gt;", body)
