import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app
from app.auth import csrf_required, hash_password, set_password, verify_password
from app.db import init_db

class AuthTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "auth.db"
        init_db(self.db_path)
        conn = sqlite3.connect(self.db_path)
        set_password(conn, "s3cr3t")
        conn.close()
        self.app = create_app(overrides={
            "DB_PATH": str(self.db_path), "SESSION_SECRET": "test-secret",
        })
        self.app.config["TESTING"] = True
        @self.app.route("/admin/_probe", methods=["POST"])
        @csrf_required
        def _probe():
            return "ok"
        self.client = self.app.test_client()
    def tearDown(self):
        self.tmp.cleanup()
    def _token(self):
        with self.client.session_transaction() as session:
            return session.get("csrf_token")
    def _login(self, password="s3cr3t"):
        token = self._token() or "t"
        with self.client.session_transaction() as session:
            session["csrf_token"] = token
        return self.client.post("/admin/login", data={
            "password": password, "csrf_token": token,
        })
    def test_correct_password_grants_session(self):
        response = self._login()
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as session:
            self.assertTrue(session.get("admin"))
    def test_wrong_password_denied(self):
        response = self._login("bad")
        self.assertEqual(response.status_code, 401)
        with self.client.session_transaction() as session:
            self.assertFalse(session.get("admin"))
    def test_off_lan_request_rejected(self):
        response = self.client.get("/admin/login", environ_overrides={"REMOTE_ADDR": "8.8.8.8"})
        self.assertEqual(response.status_code, 403)

    def test_tailscale_request_allowed(self):
        response = self.client.get("/admin/login", environ_overrides={"REMOTE_ADDR": "100.124.24.71"})
        self.assertEqual(response.status_code, 200)
    def test_post_without_csrf_rejected(self):
        self._login()
        response = self.client.post("/admin/_probe", data={})
        self.assertIn(response.status_code, (400, 403))
    def test_valid_csrf_token_accepted(self):
        self._login()
        response = self.client.post("/admin/_probe", data={"csrf_token": self._token()})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, b"ok")
    def test_password_hash_uses_pbkdf2_and_constant_time_compare(self):
        stored = hash_password("s3cr3t")
        self.assertTrue(stored.startswith("pbkdf2_sha256$"))
        self.assertTrue(verify_password(stored, "s3cr3t"))
        self.assertFalse(verify_password(stored, "wrong"))
