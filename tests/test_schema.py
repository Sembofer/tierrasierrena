import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.db import backup_db, connect, init_db, register_video, visible_videos

class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "tierrasierrena.db"
        init_db(self.db_path)
        self.conn = connect(self.db_path)
    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()
    def test_wal_and_foreign_keys_enabled(self):
        self.assertEqual(self.conn.execute("PRAGMA journal_mode").fetchone()[0], "wal")
        self.assertEqual(self.conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
    def test_date_lock_primary_key_prevents_double_booking(self):
        self.conn.execute("INSERT INTO date_locks(date) VALUES ('2026-12-01')")
        self.conn.commit()
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("INSERT INTO date_locks(date) VALUES ('2026-12-01')")
    def test_foreign_key_rejects_unknown_event(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO reservations(id, event_id, requested_start, requested_end,"
                " client_name, email, status, created_at) VALUES (?,?,?,?,?,?,?,?)",
                ("r1", "missing", "2026-12-01T10:00", "2026-12-01T12:00",
                 "Ana", "ana@example.com", "pending", "2026-11-29T00:00"),
            )
    def test_status_checks_reject_invalid_values(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO events(id,title,starts_at,status,created_at,updated_at)"
                " VALUES (?,?,?,?,?,?)",
                ("e1", "Concierto", "2026-12-01T20:00", "bogus", "now", "now"),
            )
        self.conn.rollback()
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO comments(id,author_name,body,moderation_status,created_at)"
                " VALUES (?,?,?,?,?)",
                ("c1", "Ana", "Hola", "maybe", "now"),
            )
    def test_backup_is_timestamped_and_restorable(self):
        backup = backup_db(self.db_path, Path(self.tmp.name) / "backups")
        self.assertRegex(backup.name, r"^tierrasierrena-\d{8}-\d{6}\.db$")
        self.assertTrue(backup.is_file())
        self.conn.execute("INSERT INTO date_locks(date) VALUES ('2026-12-02')")
        self.conn.commit()
        self.conn.close()
        for suffix in ("-wal", "-shm"):
            Path(str(self.db_path) + suffix).unlink(missing_ok=True)
        backup.replace(self.db_path)
        restored = connect(self.db_path)
        self.assertEqual(restored.execute("SELECT COUNT(*) FROM date_locks").fetchone()[0], 0)
        restored.close()
    def test_non_fast_start_video_is_hidden(self):
        register_video(self.conn, "v1", "Mala", "x.mp4", False)
        register_video(self.conn, "v2", "Buena", "y.mp4", True)
        self.conn.commit()
        self.assertEqual([row["id"] for row in visible_videos(self.conn)], ["v2"])
