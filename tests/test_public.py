import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app
from app.db import init_db, register_video

NOW = "2026-11-29T12:00:00+00:00"


class PublicReadsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.video_root = root / "videos"
        self.video_root.mkdir()
        (self.video_root / "good.mp4").write_bytes(b"video")
        self.db_path = root / "public.db"
        init_db(self.db_path)
        self.conn = sqlite3.connect(self.db_path)
        self.app = create_app(overrides={
            "DB_PATH": str(self.db_path),
            "VIDEO_ROOT": str(self.video_root),
            "SESSION_SECRET": "test-secret",
            "WHATSAPP_NUMBER": "5215551234567",
        })
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def _add_video(self, video_id, title, filename="good.mp4", fast=True):
        register_video(self.conn, video_id, title, filename, fast)
        self.conn.commit()

    def _add_event(self, event_id, title, status):
        self.conn.execute(
            "INSERT INTO events(id,title,starts_at,status,created_at,updated_at)"
            " VALUES (?,?,?,?,?,?)",
            (event_id, title, "2026-12-15T20:00", status, NOW, NOW),
        )
        self.conn.commit()

    def test_empty_catalog_shows_spanish_empty_state(self):
        response = self.client.get("/")
        body = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Todavía no hay videos publicados", body)
        self.assertNotIn("/watch/", body)

    def test_visible_fast_start_video_shown_with_player_link(self):
        self._add_video("v1", "Corrido de la sierra")
        body = self.client.get("/").get_data(as_text=True)
        self.assertIn("Corrido de la sierra", body)
        self.assertIn("/watch/v1", body)

    def test_non_fast_start_and_missing_file_are_hidden(self):
        self._add_video("bad", "Video sin inicio rapido", fast=False)
        self._add_video("gone", "Video sin archivo", filename="missing.mp4")
        body = self.client.get("/").get_data(as_text=True)
        self.assertNotIn("Video sin inicio rapido", body)
        self.assertNotIn("Video sin archivo", body)

    def test_draft_event_hidden_published_event_shown(self):
        self._add_event("e1", "Festival de la sierra", "draft")
        body = self.client.get("/calendar").get_data(as_text=True)
        self.assertNotIn("Festival de la sierra", body)
        self._add_event("e2", "Concierto de diciembre", "published")
        body = self.client.get("/calendar").get_data(as_text=True)
        self.assertIn("Concierto de diciembre", body)
        self.assertNotIn("Festival de la sierra", body)

    def test_spanish_labels_on_all_public_pages(self):
        home = self.client.get("/").get_data(as_text=True)
        self.assertIn('lang="es-MX"', home)
        self.assertIn("Nuestros videos", home)
        self._add_event("e2", "Concierto de diciembre", "published")
        calendar = self.client.get("/calendar").get_data(as_text=True)
        self.assertIn("Próximos eventos", calendar)
        self.assertIn("wa.me/5215551234567", calendar)

    def test_titles_are_autoescaped(self):
        self._add_video("xss", "<script>alert(1)</script>")
        body = self.client.get("/").get_data(as_text=True)
        self.assertNotIn("<script>alert(1)</script>", body)
        self.assertIn("&lt;script&gt;", body)

    def test_player_and_stream_routes_coexist(self):
        self._add_video("v1", "Corrido de la sierra")
        watch = self.client.get("/watch/v1")
        self.assertEqual(watch.status_code, 200)
        watch_body = watch.get_data(as_text=True)
        self.assertIn("<video", watch_body)
        self.assertIn("/v/v1", watch_body)
        stream = self.client.get("/v/v1", headers={"Range": "bytes=0-3"})
        self.assertEqual(stream.status_code, 206)
        self.assertEqual(stream.data, b"vide")
        self.assertEqual(stream.headers.get("Content-Range"), "bytes 0-3/5")

    def test_static_assets_are_served(self):
        css = self.client.get("/static/css/site.css")
        js = self.client.get("/static/js/public.js")
        self.assertEqual(css.status_code, 200)
        self.assertEqual(js.status_code, 200)
        self.assertIn("wa.me", js.get_data(as_text=True))
        css.close()
        js.close()


if __name__ == "__main__":
    unittest.main()
