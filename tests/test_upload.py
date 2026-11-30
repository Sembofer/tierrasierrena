import io
import os
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from app import create_app
from app.auth import set_password
from app.db import connect, init_db, register_video, visible_videos
from app.upload import UPLOAD_LOCK, ingest_existing_file, probe_mp4, validate_video_file, video_storage_used_bytes


def make_box(box_type, payload=b""):
    return (8 + len(payload)).to_bytes(4, "big") + box_type + payload


def make_ftyp(major=b"isom", minor=b"\0\0\0\0", compat=(b"isom", b"avc1")):
    payload = major + minor + b"".join(compat)
    return make_box(b"ftyp", payload)


def make_minimal_mp4(fast_start=True):
    ftyp = make_ftyp()
    moov = make_box(b"moov", b"")
    mdat = make_box(b"mdat", b"0123456789abcdef")
    if fast_start:
        return ftyp + moov + mdat
    return ftyp + mdat + moov


class _VideoTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.video_root = self.root / "videos"
        self.video_root.mkdir()
        self.db_path = self.root / "upload.db"
        init_db(self.db_path, backup_dir=self.root / "backups", video_root=self.video_root)
        conn = sqlite3.connect(self.db_path)
        set_password(conn, "s3cr3t")
        conn.commit()
        conn.close()
        self.overrides = {
            "DB_PATH": str(self.db_path),
            "VIDEO_ROOT": str(self.video_root),
            "BACKUP_DIR": str(self.root / "backups"),
            "SESSION_SECRET": "test-secret",
            "MAX_UPLOAD_BYTES": 128,
            "VIDEO_LIBRARY_BUDGET_BYTES": 256,
            "UPLOAD_CHUNK_SIZE": 64 * 1024,
            "MP4_PROBE_MAX_BYTES": 8 * 1024 * 1024,
            "MP4_PROBE_MAX_BOXES": 64,
        }
        self.app = create_app(overrides=self.overrides)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def _login(self):
        token = "csrf-token"
        with self.client.session_transaction() as session:
            session["csrf_token"] = token
            session["admin"] = True
        return token

    def _upload(self, data, headers=None, environ=None):
        kwargs = {}
        if headers:
            kwargs["headers"] = headers
        if environ:
            kwargs["environ_overrides"] = environ
        return self.client.post("/admin/videos/upload", data=data, **kwargs)

    def _video_rows(self):
        conn = connect(self.db_path)
        try:
            return conn.execute("SELECT * FROM videos ORDER BY added_at, id").fetchall()
        finally:
            conn.close()

    def _count_temp_files(self):
        return [p.name for p in self.video_root.iterdir() if p.name.startswith(".ingest-") and p.name.endswith(".tmp")]


class UploadSlice1Tests(_VideoTestBase):
    # 5.1 Guarded upload ingest
    def test_valid_upload_writes_opaque_name_64k_chunks_atomic_rename(self):
        token = self._login()
        payload = make_minimal_mp4(True)
        data = {
            "title": "Clip valido",
            "performer": "Banda",
            "csrf_token": token,
            "video": (io.BytesIO(payload), "clip.mp4"),
        }
        response = self._upload(data)
        self.assertEqual(response.status_code, 201)
        body = response.get_json()
        self.assertEqual(body["reason"], "accepted")
        rows = self._video_rows()
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertRegex(row["stored_filename"], r"^[0-9a-f]{32}\.mp4$")
        self.assertEqual(row["visible"], 0)
        self.assertEqual(row["fast_start"], 0)
        self.assertEqual(row["ingest_status"], "accepted")
        self.assertEqual(row["ingest_reason"], "accepted")
        self.assertEqual(row["source_kind"], "upload")
        self.assertEqual(row["file_size_bytes"], len(payload))
        stored = self.video_root / row["stored_filename"]
        self.assertTrue(stored.is_file())
        self.assertEqual(stored.read_bytes(), payload)
        self.assertEqual(self._count_temp_files(), [])

    def test_upload_rejects_traversal_symlink_and_double_extension(self):
        token = self._login()
        payload = make_minimal_mp4(True)
        cases = ["../evil.mp4", "clip.exe.mp4", "clip.mp4.exe"]
        for name in cases:
            data = {
                "title": "Malo",
                "csrf_token": token,
                "video": (io.BytesIO(payload), name),
            }
            response = self._upload(data)
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.get_json()["reason"], "not_mp4")
        # symlink target inside video root must not be used as temp/write target
        target = self.video_root / "target.mp4"
        target.write_bytes(b"old")
        link = self.video_root / ".ingest-link.tmp"
        try:
            os.symlink(target, link)
        except (OSError, NotImplementedError):
            self.skipTest("symlink not supported")
        try:
            data = {
                "title": "Seguro",
                "csrf_token": token,
                "video": (io.BytesIO(payload), "ok.mp4"),
            }
            response = self._upload(data)
            self.assertEqual(response.status_code, 201)
            self.assertEqual(target.read_bytes(), b"old")
            self.assertEqual([p for p in self._count_temp_files() if p != ".ingest-link.tmp"], [])
        finally:
            link.unlink(missing_ok=True)

    def test_failed_upload_leaves_no_partial_file(self):
        token = self._login()

        class BadStream(io.BytesIO):
            def read(self, *args, **kwargs):
                if self.tell() > 0:
                    raise RuntimeError("boom")
                return super().read(*args, **kwargs)

        data = {
            "title": "Falla",
            "csrf_token": token,
            "video": (BadStream(make_minimal_mp4(True)), "clip.mp4"),
        }
        with self.assertRaises(RuntimeError):
            self.client.post("/admin/videos/upload", data=data)
        self.assertEqual(self._count_temp_files(), [])
        # only symlink/target from other test may exist? fresh setUp means no.
        leftovers = [p for p in self.video_root.iterdir() if p.is_file()]
        self.assertEqual(leftovers, [])
        conn = connect(self.db_path)
        try:
            count = conn.execute("SELECT COUNT(*) c FROM videos").fetchone()["c"]
        finally:
            conn.close()
        self.assertEqual(count, 0)

    # 5.2 MP4 container validation
    def test_valid_mp4_layout_accepted(self):
        path = self.video_root / "ok.mp4"
        path.write_bytes(make_minimal_mp4(True))
        ok, reason = probe_mp4(path)
        self.assertTrue(ok)
        self.assertEqual(reason, "accepted")

    def test_rejects_non_mp4_suffix_brand_and_no_fast_start(self):
        token = self._login()
        bad_suffix = {
            "title": "Exe",
            "csrf_token": token,
            "video": (io.BytesIO(b"MZ" + b"0" * 64), "clip.exe"),
        }
        r = self._upload(bad_suffix)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["reason"], "not_mp4")

        bad_brand = self.video_root / "badbrand.mp4"
        bad_brand.write_bytes(make_box(b"ftyp", b"evil" + b"\0\0\0\0") + make_box(b"moov") + make_box(b"mdat", b"x"))
        ok, reason = validate_video_file(bad_brand, declared_name="badbrand.mp4")
        self.assertFalse(ok)
        self.assertEqual(reason, "not_mp4")

        no_fast = self.video_root / "nofast.mp4"
        no_fast.write_bytes(make_minimal_mp4(False))
        ok, reason = validate_video_file(no_fast, declared_name="nofast.mp4")
        self.assertFalse(ok)
        self.assertEqual(reason, "no_fast_start")

    def test_truncated_layout_non_conforming(self):
        truncated = self.video_root / "trunc.mp4"
        good = make_minimal_mp4(True)
        truncated.write_bytes(good[: len(good) - 4])
        ok, reason = probe_mp4(truncated)
        self.assertFalse(ok)
        self.assertEqual(reason, "not_mp4")

        oob = self.video_root / "oob.mp4"
        # ftyp declares absurd size beyond file
        oob.write_bytes((4096).to_bytes(4, "big") + b"ftyp" + b"isom" + b"\0\0\0\0")
        ok, reason = probe_mp4(oob)
        self.assertFalse(ok)
        self.assertEqual(reason, "not_mp4")

    # 5.3 Upload size and cumulative budget
    def test_per_file_cap_rejects_without_partial_file(self):
        token = self._login()
        self.app.config["MAX_UPLOAD_BYTES"] = 16
        payload = make_minimal_mp4(True)
        self.assertGreater(len(payload), 16)
        data = {
            "title": "Grande",
            "csrf_token": token,
            "video": (io.BytesIO(payload), "big.mp4"),
        }
        response = self._upload(data)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["reason"], "oversize")
        rows = self._video_rows()
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["ingest_status"], "rejected")
        self.assertEqual(row["ingest_reason"], "oversize")
        self.assertEqual(row["visible"], 0)
        self.assertEqual(row["fast_start"], 0)
        self.assertLessEqual(row["file_size_bytes"], 16)
        stored = self.video_root / row["stored_filename"]
        self.assertTrue(stored.is_file())
        self.assertLessEqual(stored.stat().st_size, 16)
        self.assertEqual(self._count_temp_files(), [])

    def test_cumulative_budget_counts_hidden_and_rejected(self):
        token = self._login()
        self.app.config["MAX_UPLOAD_BYTES"] = 128
        self.app.config["VIDEO_LIBRARY_BUDGET_BYTES"] = 80
        payload = make_minimal_mp4(True)  # 56 bytes
        first = self._upload({
            "title": "Primero",
            "csrf_token": token,
            "video": (io.BytesIO(payload), "a.mp4"),
        })
        self.assertEqual(first.status_code, 201)
        second = self._upload({
            "title": "Segundo",
            "csrf_token": token,
            "video": (io.BytesIO(payload), "b.mp4"),
        })
        self.assertEqual(second.status_code, 400)
        self.assertEqual(second.get_json()["reason"], "budget_exceeded")
        rows = self._video_rows()
        self.assertEqual(len(rows), 2)
        total = sum((self.video_root / r["stored_filename"]).stat().st_size for r in rows)
        self.assertLessEqual(total, 80)
        self.assertTrue(any(r["ingest_reason"] == "budget_exceeded" for r in rows))
        self.assertTrue(any(r["file_size_bytes"] > 0 and r["ingest_reason"] == "budget_exceeded" for r in rows))
        self.assertEqual(self._count_temp_files(), [])

    def test_concurrent_uploads_serialized(self):
        token = self._login()
        self.app.config["MAX_UPLOAD_BYTES"] = 128
        self.app.config["VIDEO_LIBRARY_BUDGET_BYTES"] = 80
        payload = make_minimal_mp4(True)  # 56 bytes
        start = threading.Barrier(3)
        results = []

        def do_upload(name):
            client = self.app.test_client()
            with client.session_transaction() as session:
                session["csrf_token"] = token
                session["admin"] = True
            start.wait(timeout=5)
            resp = client.post("/admin/videos/upload", data={
                "title": name,
                "csrf_token": token,
                "video": (io.BytesIO(payload), f"{name}.mp4"),
            })
            results.append(resp)

        t1 = threading.Thread(target=do_upload, args=("uno",))
        t2 = threading.Thread(target=do_upload, args=("dos",))
        t1.start()
        t2.start()
        start.wait(timeout=5)
        t1.join(timeout=10)
        t2.join(timeout=10)
        self.assertEqual(len(results), 2)
        reasons = sorted(r.get_json()["reason"] for r in results)
        self.assertIn("accepted", reasons)
        self.assertIn("budget_exceeded", reasons)
        rows = self._video_rows()
        total = sum((self.video_root / r["stored_filename"]).stat().st_size for r in rows)
        self.assertLessEqual(total, 80)
        self.assertEqual(self._count_temp_files(), [])

    # 5.4 Rejected upload handling
    def test_rejected_file_hidden_unstreamable_and_visible_to_admin(self):
        token = self._login()
        self.app.config["MAX_UPLOAD_BYTES"] = 16
        payload = make_minimal_mp4(True)
        response = self._upload({
            "title": "Rechazado",
            "csrf_token": token,
            "video": (io.BytesIO(payload), "bad.mp4"),
        })
        self.assertEqual(response.status_code, 400)
        row = self._video_rows()[0]
        self.assertEqual(row["visible"], 0)
        self.assertEqual(row["fast_start"], 0)
        self.assertEqual(row["ingest_reason"], "oversize")
        # public catalog/stream must deny
        public = self.app.test_client()
        catalog = public.get("/")
        self.assertNotIn("Rechazado", catalog.get_data(as_text=True))
        stream = public.get(f"/v/{row['id']}")
        self.assertEqual(stream.status_code, 404)
        # admin list/status - route exists in Slice 1? 4.1 is Slice 2, but 5.4 says admin status must show reason.
        # Design has GET /admin/videos in routes table; it's Phase 4.1 in tasks? tasks put 4.1 in Slice 2.
        # Requirement says admin status MUST show reason; Slice 1 has no admin UI route. We'll verify via DB/admin_videos query and upload response reason code.
        conn = connect(self.db_path)
        try:
            rows = conn.execute("SELECT ingest_reason, visible, fast_start FROM videos WHERE id=?", (row["id"],)).fetchone()
        finally:
            conn.close()
        self.assertEqual(rows["ingest_reason"], "oversize")

    # 5.7 Manual recovery ingest
    def test_register_video_legacy_and_validator(self):
        # legacy synthetic-payload caller keeps working
        conn = connect(self.db_path)
        try:
            register_video(conn, "legacy1", "Legacy", "legacy.mp4", True)
            conn.commit()
            rows = visible_videos(conn)
        finally:
            conn.close()
        self.assertEqual([r["id"] for r in rows], ["legacy1"])

        # shared validator governs ingest_existing_file visibility
        src = self.root / "recovery.mp4"
        src.write_bytes(make_minimal_mp4(True))
        result = ingest_existing_file(
            config=self.app.config,
            db_path=self.db_path,
            source_path=src,
            title="Recuperado",
        )
        self.assertEqual(result["reason"], "accepted")
        conn = connect(self.db_path)
        try:
            row = conn.execute("SELECT * FROM videos WHERE id=?", (result["video_id"],)).fetchone()
        finally:
            conn.close()
        self.assertEqual(row["source_kind"], "recovery")
        self.assertEqual(row["visible"], 0)
        self.assertEqual(row["fast_start"], 0)

    # 5.9 Protected admin video routes (Slice 1 subset)
    def test_video_admin_routes_require_lan_and_login(self):
        token = self._login()
        payload = make_minimal_mp4(True)
        data = {
            "title": "Clip",
            "csrf_token": token,
            "video": (io.BytesIO(payload), "clip.mp4"),
        }
        response = self.client.post("/admin/videos/upload", data=data, environ_overrides={"REMOTE_ADDR": "8.8.8.8"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(len(self._video_rows()), 0)

    def test_anonymous_video_admin_redirects_to_login(self):
        response = self.client.post("/admin/videos/upload", data={})
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login", response.headers.get("Location", ""))

    def test_upload_csrf_hidden_form_field_required(self):
        with self.client.session_transaction() as session:
            session["csrf_token"] = "token"
            session["admin"] = True
        payload = make_minimal_mp4(True)
        response = self.client.post("/admin/videos/upload", data={
            "title": "Sin CSRF",
            "video": (io.BytesIO(payload), "clip.mp4"),
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(self._video_rows()), 0)

    def test_header_only_csrf_token_is_ignored(self):
        with self.client.session_transaction() as session:
            session["csrf_token"] = "token"
            session["admin"] = True
        payload = make_minimal_mp4(True)
        response = self.client.post(
            "/admin/videos/upload",
            data={"title": "Header", "video": (io.BytesIO(payload), "clip.mp4")},
            headers={"X-CSRF-Token": "token", "X-CSRFToken": "token"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(self._video_rows()), 0)

    # 5.10 No new public video admin surface (Slice 1 subset)
    def test_error_response_exposes_reason_code_only(self):
        token = self._login()
        self.app.config["MAX_UPLOAD_BYTES"] = 8
        response = self._upload({
            "title": "Grande",
            "csrf_token": token,
            "video": (io.BytesIO(make_minimal_mp4(True)), "big.mp4"),
        })
        self.assertEqual(response.status_code, 400)
        body = response.get_data(as_text=True)
        self.assertIn("oversize", body)
        self.assertNotIn(str(self.video_root), body)
        self.assertNotIn("Traceback", body)
        self.assertNotIn("/mnt/", body)


class UploadSlice2Tests(_VideoTestBase):
    def _login_client(self, client, token="csrf-token"):
        with client.session_transaction() as session:
            session["csrf_token"] = token
            session["admin"] = True
        return token

    def _submit_upload(self, title, payload=None, name="clip.mp4", client=None, token="csrf-token"):
        active = client or self.client
        self._login_client(active, token)
        return active.post("/admin/videos/upload", data={
            "title": title,
            "csrf_token": token,
            "video": (io.BytesIO(payload if payload is not None else make_minimal_mp4(True)), name),
        })

    def _post(self, path, token=None, data=None):
        payload = dict(data or {})
        if token is not None:
            payload["csrf_token"] = token
        return self.client.post(path, data=payload)

    def _row(self, video_id):
        conn = connect(self.db_path)
        try:
            return conn.execute("SELECT * FROM videos WHERE id=?", (video_id,)).fetchone()
        finally:
            conn.close()

    # 5.5 Hidden-until-publish curation
    def test_upload_hidden_until_curated_publish_and_public_filter(self):
        token = self._login()
        response = self._submit_upload("Clip pendiente", token=token)
        self.assertEqual(response.status_code, 201)
        video_id = response.get_json()["video_id"]
        public = self.app.test_client()
        self.assertNotIn("Clip pendiente", public.get("/").get_data(as_text=True))
        self.assertEqual(public.get(f"/v/{video_id}").status_code, 404)

        self.app.config["MAX_UPLOAD_BYTES"] = 16
        rejected = self._submit_upload("Clip rechazado", token=token)
        self.assertEqual(rejected.status_code, 400)
        rejected_id = rejected.get_json()["video_id"]
        bad_publish = self._post(f"/admin/videos/{rejected_id}/publish", token)
        self.assertEqual(bad_publish.status_code, 400)
        self.assertEqual(bad_publish.get_json()["reason"], "not_conforming")
        self.assertEqual(public.get(f"/v/{rejected_id}").status_code, 404)

        published = self._post(f"/admin/videos/{video_id}/publish", token)
        self.assertEqual(published.status_code, 200)
        row = self._row(video_id)
        self.assertEqual((row["visible"], row["fast_start"]), (1, 1))
        self.assertIn("Clip pendiente", public.get("/").get_data(as_text=True))
        stream = public.get(f"/v/{video_id}")
        self.assertEqual(stream.status_code, 200)
        self.assertEqual(stream.get_data(), make_minimal_mp4(True))

    # 5.6 Delete and replace
    def test_admin_delete_uploaded_video(self):
        token = self._login()
        response = self._submit_upload("Clip a eliminar", token=token)
        video_id = response.get_json()["video_id"]
        stored = self.video_root / self._row(video_id)["stored_filename"]

        legacy = self.video_root / "legacy.mp4"
        legacy.write_bytes(make_minimal_mp4(True))
        conn = connect(self.db_path)
        try:
            register_video(conn, "legacy-id", "Legacy", "legacy.mp4", True)
            conn.commit()
        finally:
            conn.close()

        deleted = self._post(f"/admin/videos/{video_id}/delete", token)
        self.assertEqual(deleted.status_code, 200)
        self.assertIsNone(self._row(video_id))
        self.assertFalse(stored.exists())
        self.assertTrue(legacy.is_file())
        self.assertIsNotNone(self._row("legacy-id"))
        self.assertEqual(self.app.test_client().get("/v/legacy-id").status_code, 200)

        again = self._post(f"/admin/videos/{video_id}/delete", token)
        self.assertEqual(again.status_code, 400)
        self.assertEqual(again.get_json()["reason"], "not_found")

    def test_admin_replace_revalidates_without_public_exposure(self):
        token = self._login()
        first = self._submit_upload("Clip original", token=token)
        video_id = first.get_json()["video_id"]
        before = self._row(video_id)
        original_bytes = (self.video_root / before["stored_filename"]).read_bytes()

        invalid = self.client.post(f"/admin/videos/{video_id}/replace", data={
            "csrf_token": token,
            "video": (io.BytesIO(b"not an mp4"), "mal.mp4"),
        })
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(invalid.get_json()["reason"], "not_mp4")
        unchanged = self._row(video_id)
        self.assertEqual(unchanged["stored_filename"], before["stored_filename"])
        self.assertEqual((unchanged["visible"], unchanged["fast_start"]), (0, 0))
        self.assertEqual((self.video_root / unchanged["stored_filename"]).read_bytes(), original_bytes)
        self.assertEqual(self._count_temp_files(), [])
        self.assertEqual(self.app.test_client().get(f"/v/{video_id}").status_code, 404)

        replacement = make_ftyp() + make_box(b"moov") + make_box(b"mdat", b"replacement-payload")
        valid = self.client.post(f"/admin/videos/{video_id}/replace", data={
            "csrf_token": token,
            "video": (io.BytesIO(replacement), "new.mp4"),
        })
        self.assertEqual(valid.status_code, 200)
        newest = self._row(video_id)
        self.assertNotEqual(newest["stored_filename"], before["stored_filename"])
        self.assertEqual((newest["visible"], newest["fast_start"]), (0, 0))
        self.assertFalse((self.video_root / before["stored_filename"]).exists())
        self.assertEqual((self.video_root / newest["stored_filename"]).read_bytes(), replacement)
        self.assertEqual(self._count_temp_files(), [])

        published = self._post(f"/admin/videos/{video_id}/publish", token)
        self.assertEqual(published.status_code, 200)
        self.assertEqual(self.app.test_client().get(f"/v/{video_id}").get_data(), replacement)

    # 5.8 Storage budget indicator
    def test_admin_storage_indicator_matches_guard(self):
        token = self._login()
        self._submit_upload("Clip aceptado", token=token)
        self.app.config["MAX_UPLOAD_BYTES"] = 16
        self._submit_upload("Evidencia retenida", token=token)
        (self.video_root / "extra.mp4").write_bytes(b"x" * 7)

        page = self.client.get("/admin/videos")
        self.assertEqual(page.status_code, 200)
        body = page.get_data(as_text=True)
        used = video_storage_used_bytes(str(self.video_root))
        budget = int(self.app.config["VIDEO_LIBRARY_BUDGET_BYTES"])
        self.assertIn(f'data-used-bytes="{used}"', body)
        self.assertIn(f'data-available-bytes="{max(0, budget - used)}"', body)
        self.assertIn("Espacio usado", body)
        self.assertIn("Disponible", body)
        self.assertIn("Tamaño excedido", body)
        self.assertNotIn(str(self.video_root), body)

    # 5.9 Protected admin video routes remainder
    def test_curation_delete_replace_require_gate_and_csrf(self):
        token = self._login()
        video_id = self._submit_upload("Clip protegido", token=token).get_json()["video_id"]
        before = self._row(video_id)
        curation_paths = (
            f"/admin/videos/{video_id}/publish",
            f"/admin/videos/{video_id}/delete",
            f"/admin/videos/{video_id}/replace",
        )

        off_lan = {"REMOTE_ADDR": "8.8.8.8"}
        self.assertEqual(self.client.get("/admin/videos", environ_overrides=off_lan).status_code, 403)
        for path in curation_paths:
            self.assertEqual(
                self.client.post(path, data={"csrf_token": token}, environ_overrides=off_lan).status_code,
                403,
            )

        anonymous = self.app.test_client()
        self.assertEqual(anonymous.get("/admin/videos").status_code, 302)
        for path in curation_paths:
            self.assertEqual(anonymous.post(path, data={}).status_code, 302)

        for path in curation_paths:
            self.assertEqual(self._post(path).status_code, 400)
        header_only = self.client.post(
            curation_paths[0], data={}, headers={"X-CSRF-Token": token}
        )
        self.assertEqual(header_only.status_code, 400)

        after = self._row(video_id)
        self.assertEqual(after["stored_filename"], before["stored_filename"])
        self.assertEqual((after["visible"], after["fast_start"]), (0, 0))

    # 5.10 No new public video admin surface remainder
    def test_no_public_upload_or_management_route(self):
        token = self._login()
        video_id = self._submit_upload("Clip privado", token=token).get_json()["video_id"]
        public_management = [
            rule.rule for rule in self.app.url_map.iter_rules()
            if not rule.rule.startswith("/admin")
            and any(part in rule.rule for part in ("upload", "publish", "delete", "replace", "/videos"))
        ]
        self.assertEqual(public_management, [])

        anonymous = self.app.test_client()
        self.assertEqual(anonymous.get("/admin/videos").status_code, 302)
        self.assertEqual(anonymous.get("/videos").status_code, 404)
        self.assertEqual(anonymous.get("/upload").status_code, 404)
        # The upload endpoint is POST-only and gated: a GET cannot serve it publicly.
        self.assertEqual(anonymous.get("/admin/videos/upload").status_code, 405)
        self.assertEqual(anonymous.post(f"/admin/videos/{video_id}/delete", data={}).status_code, 302)
        self.assertIsNotNone(self._row(video_id))

    def test_video_root_has_no_directory_listing(self):
        self._login()
        stored_name = self._row(
            self._submit_upload("Clip secreto").get_json()["video_id"]
        )["stored_filename"]
        (self.video_root / "secreto.txt").write_bytes(b"secreto")

        anonymous = self.app.test_client()
        for url in ("/videos", "/videos/", f"/videos/{stored_name}", f"/v/{stored_name}"):
            response = anonymous.get(url)
            self.assertEqual(response.status_code, 404, url)
            body = response.get_data(as_text=True)
            self.assertNotIn(stored_name, body)
            self.assertNotIn("secreto", body)
            self.assertNotIn(str(self.video_root), body)

        listing_rules = [
            rule.rule for rule in self.app.url_map.iter_rules()
            if not rule.rule.startswith("/admin")
            and any(part in rule.rule for part in ("videos", "upload"))
        ]
        self.assertEqual(listing_rules, [])

    # W3 regression: generic failures are logged server-side, never echoed to clients.
    def test_upload_failed_logs_server_side_without_path_disclosure(self):
        from unittest import mock

        token = self._login()
        with mock.patch("app.admin_upload.ingest_upload", side_effect=RuntimeError("boom")):
            with self.assertLogs(level="ERROR") as logs:
                response = self._upload({
                    "title": "Falla inesperada",
                    "csrf_token": token,
                    "video": (io.BytesIO(make_minimal_mp4(True)), "clip.mp4"),
                })
        self.assertEqual(response.status_code, 400)
        body = response.get_data(as_text=True)
        self.assertIn("upload_failed", body)
        self.assertNotIn("boom", body)
        self.assertNotIn(str(self.video_root), body)
        self.assertTrue(any("video ingest failed" in line for line in logs.output))


if __name__ == "__main__":
    unittest.main()
