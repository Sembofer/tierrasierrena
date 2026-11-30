import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app
from app.db import init_db, register_video

PAYLOAD = bytes(i % 251 for i in range(300))
CHUNK_SIZE = 64 * 1024


class RangeStreamingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.video_root = root / "videos"
        self.video_root.mkdir()
        (self.video_root / "clip.mp4").write_bytes(PAYLOAD)
        self.db_path = root / "range.db"
        init_db(self.db_path)
        connection = sqlite3.connect(self.db_path)
        register_video(connection, "clip-id", "Clip", "clip.mp4", True)
        register_video(connection, "escaping-id", "Escaping", "../outside.mp4", True)
        connection.commit()
        connection.close()
        self.app = create_app(overrides={
            "DB_PATH": str(self.db_path),
            "VIDEO_ROOT": str(self.video_root),
            "SESSION_SECRET": "test-secret",
        })
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def _get(self, path, headers=None):
        return self.client.get(path, headers=headers or {})

    def test_partial_range_returns_exact_bytes_and_headers(self):
        response = self._get("/v/clip-id", {"Range": "bytes=100-199"})
        self.assertEqual(response.status_code, 206)
        self.assertEqual(response.data, PAYLOAD[100:200])
        self.assertEqual(response.headers.get("Accept-Ranges"), "bytes")
        self.assertEqual(response.headers.get("Content-Range"), "bytes 100-199/300")
        self.assertEqual(response.headers.get("Content-Length"), "100")
        self.assertEqual(response.headers.get("Content-Type"), "video/mp4")
        self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")

    def test_unsatisfiable_range_returns_416(self):
        response = self._get("/v/clip-id", {"Range": "bytes=400-499"})
        self.assertEqual(response.status_code, 416)
        self.assertEqual(response.headers.get("Content-Range"), "bytes */300")
        self.assertEqual(response.data, b"")

    def test_malformed_range_returns_416(self):
        response = self._get("/v/clip-id", {"Range": "bytes=abc-def"})
        self.assertEqual(response.status_code, 416)

    def test_request_without_range_returns_full_body(self):
        response = self._get("/v/clip-id")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, PAYLOAD)
        self.assertEqual(response.headers.get("Content-Length"), "300")
        self.assertEqual(response.headers.get("Accept-Ranges"), "bytes")
        self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")

    def test_unknown_and_filename_ids_are_denied(self):
        for video_id in ("missing-id", "clip.mp4"):
            response = self._get("/v/" + video_id)
            self.assertEqual(response.status_code, 404)
            body = response.get_data(as_text=True)
            self.assertNotIn("clip.mp4", body)
            self.assertNotIn(str(self.video_root), body)

    def test_traversal_id_is_denied_without_path_disclosure(self):
        response = self._get("/v/..%2F..%2Foutside.mp4")
        self.assertIn(response.status_code, (403, 404))
        body = response.get_data(as_text=True)
        self.assertNotIn("outside.mp4", body)
        self.assertNotIn(str(self.video_root), body)

    def test_registered_escaping_filename_is_denied(self):
        response = self._get("/v/escaping-id")
        self.assertIn(response.status_code, (403, 404))
        body = response.get_data(as_text=True)
        self.assertNotIn("outside.mp4", body)
        self.assertNotIn(str(self.video_root), body)

    def test_stream_is_chunked_at_64_kib(self):
        large = bytes(i % 251 for i in range(CHUNK_SIZE + 5))
        (self.video_root / "large.mp4").write_bytes(large)
        connection = sqlite3.connect(self.db_path)
        register_video(connection, "large-id", "Large", "large.mp4", True)
        connection.commit()
        connection.close()
        response = self._get("/v/large-id")
        self.assertEqual(response.status_code, 200)
        chunks = list(response.response)
        self.assertTrue(chunks)
        self.assertLessEqual(max(len(chunk) for chunk in chunks), CHUNK_SIZE)
        self.assertEqual(b"".join(chunks), large)


if __name__ == "__main__":
    unittest.main()
