import sqlite3, tempfile, unittest
from pathlib import Path
from app import create_app
from app.auth import new_csrf_token, set_password
from app.db import init_db
from app.reservations import approve, cancel

NOW = "2026-11-29T12:00:00+00:00"
START = "2026-12-15T20:00"
END = "2026-12-15T23:00"


class ReservationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "reservations.db"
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

    def _insert(self, reservation_id, start=START):
        self._sql("INSERT INTO reservations(id,requested_start,requested_end,client_name,email,status,created_at)"
                  " VALUES (?,?,?,'Ana','ana@example.com','pending',?)", (reservation_id, start, END, NOW))

    def _booking(self):
        return {"client_name": "Luis", "email": "luis@example.com",
                "requested_start": START, "requested_end": END}

    def test_booking_creates_pending_and_prefills_whatsapp_without_email(self):
        self.assertIn('name="csrf_token"', self.client.get("/booking").get_data(as_text=True))
        response = self._post("/booking", self._booking())
        self.assertEqual(response.status_code, 302)
        page = self.client.get(response.headers["Location"]).get_data(as_text=True)
        self.assertIn("wa.me/5215551234567?text=", page)
        self.assertIn("2026-12-15T20:00", page)
        self.assertEqual(self._sql("SELECT status FROM reservations")[0][0], "pending")
        source = Path("app/reservations.py").read_text(encoding="utf-8")
        self.assertNotIn("smtplib", source)
        self.assertNotIn("sendmail", source)

    def test_approve_blocks_date_and_second_booking_barred(self):
        self._insert("r1")
        self.assertEqual(self._post("/admin/reservations/r1/approve").status_code, 302)
        self.assertEqual(self._sql("SELECT date FROM date_locks")[0][0], "2026-12-15")
        self.assertEqual(self._sql("SELECT status FROM reservations WHERE id='r1'")[0][0], "confirmed")
        self._insert("r2")
        self.assertFalse(approve(str(self.db), "r2"))
        self.assertEqual(self._sql("SELECT status FROM reservations WHERE id='r2'")[0][0], "pending")
        self.assertEqual(len(self._sql("SELECT date FROM date_locks")), 1)
        self.assertIn("Fechas no disponibles", self.client.get("/booking").get_data(as_text=True))
        blocked = self._post("/booking", self._booking())
        self.assertEqual(blocked.status_code, 409)
        self.assertIn("no está disponible", blocked.get_data(as_text=True))
        self.assertEqual(len(self._sql("SELECT id FROM reservations")), 2)

    def test_cancel_unblocks_date_and_allows_new_booking(self):
        self._insert("r1")
        self.assertTrue(approve(str(self.db), "r1"))
        self.assertEqual(self._post("/admin/reservations/r1/cancel").status_code, 302)
        self.assertEqual(self._sql("SELECT date FROM date_locks"), [])
        self.assertEqual(self._sql("SELECT status FROM reservations WHERE id='r1'")[0][0], "cancelled")
        self.assertEqual(self._post("/booking", self._booking()).status_code, 302)
        self.assertEqual(len(self._sql("SELECT id FROM reservations")), 2)

    def test_admin_decision_requires_login_and_csrf(self):
        self._insert("r1")
        anonymous = self.app.test_client()
        response = anonymous.post("/admin/reservations/r1/approve", data={"csrf_token": "t"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.post("/admin/reservations/r1/approve", data={}).status_code, 400)
        self.assertEqual(self._sql("SELECT status FROM reservations WHERE id='r1'")[0][0], "pending")
