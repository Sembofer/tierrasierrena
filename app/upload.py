"""Guarded video ingest: MP4 probe, accounting, and safe file writes."""

from __future__ import annotations

import os
import sqlite3
import threading
import uuid
from pathlib import Path

from .db import connect

UPLOAD_LOCK = threading.Lock()
ALLOWED_FTYP_BRANDS = {b"isom", b"iso2", b"mp41", b"mp42", b"avc1", b"M4V ", b"M4VP"}


class IngestError(ValueError):
    """Controlled ingest rejection with a reason code."""

    def __init__(self, reason_code: str):
        super().__init__(reason_code)
        self.reason_code = reason_code


def _config_int(config, key, default):
    try:
        return int(config.get(key, default))
    except (TypeError, ValueError):
        return int(default)


def video_storage_used_bytes(video_root):
    """Count all regular files directly under VIDEO_ROOT, including retained rejects."""
    root = Path(video_root)
    try:
        with os.scandir(root) as entries:
            total = 0
            for entry in entries:
                try:
                    if entry.is_file(follow_symlinks=False):
                        total += entry.stat(follow_symlinks=False).st_size
                except OSError:
                    continue
            return total
    except FileNotFoundError:
        return 0


def _new_opaque_name():
    return f"{uuid.uuid4().hex}.mp4"


def _temp_path(video_root):
    return Path(video_root) / f".ingest-{uuid.uuid4().hex}.tmp"


def _validate_storage_name(name):
    if not isinstance(name, str) or not name:
        raise IngestError("invalid_name")
    if Path(name).name != name or "/" in name or "\\" in name:
        raise IngestError("invalid_name")
    if ".." in Path(name).parts:
        raise IngestError("invalid_name")
    return name


def _ensure_inside_root(root, candidate):
    root_resolved = Path(root).resolve()
    resolved = Path(candidate).resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise IngestError("invalid_name") from exc
    return resolved


def stored_file_path(video_root, stored_filename, source_kind):
    """Resolve an owned opaque file inside VIDEO_ROOT; None for legacy, unsafe or missing files."""
    if source_kind not in ("upload", "recovery"):
        return None
    try:
        name = _validate_storage_name(stored_filename)
    except IngestError:
        return None
    root = Path(video_root).resolve()
    try:
        candidate = _ensure_inside_root(root, root / name)
    except IngestError:
        return None
    return candidate if candidate.is_file() else None


def _config_limits(config):
    return (
        _config_int(config, "MAX_UPLOAD_BYTES", 2 * 1024 * 1024 * 1024),
        _config_int(config, "VIDEO_LIBRARY_BUDGET_BYTES", 40 * 1024 * 1024 * 1024),
        _config_int(config, "UPLOAD_CHUNK_SIZE", 64 * 1024),
        _config_int(config, "MP4_PROBE_MAX_BYTES", 8 * 1024 * 1024),
        _config_int(config, "MP4_PROBE_MAX_BOXES", 64),
    )


def _read_atom_header(handle, offset, file_size):
    header = handle.read(8)
    if len(header) < 8:
        return None
    size = int.from_bytes(header[:4], "big")
    atom_type = header[4:8]
    header_len = 8
    if size == 1:
        large = handle.read(8)
        if len(large) < 8:
            return None
        size = int.from_bytes(large, "big")
        header_len = 16
    if size == 0:
        if offset + header_len > file_size:
            return None
        size = file_size - offset
    if size < header_len:
        return None
    end = offset + size
    if end > file_size:
        return None
    return {"type": atom_type, "size": size, "offset": offset, "end": end, "header_len": header_len}


def probe_mp4(path, *, max_bytes=8 * 1024 * 1024, max_boxes=64):
    """Bounded top-level MP4 probe. Container/layout only, no codec decode."""
    file_path = Path(path)
    try:
        file_size = file_path.stat().st_size
    except OSError:
        return False, "not_mp4"
    if file_size <= 0:
        return False, "not_mp4"
    try:
        with file_path.open("rb") as handle:
            offset = 0
            box_count = 0
            saw_ftyp = False
            saw_moov = False
            saw_mdat = False
            moov_before_mdat = False
            while offset < file_size:
                if box_count >= max_boxes or offset >= max_bytes:
                    return False, "not_mp4"
                handle.seek(offset)
                atom = _read_atom_header(handle, offset, file_size)
                if atom is None:
                    return False, "not_mp4"
                box_count += 1
                atom_type = atom["type"]
                if box_count == 1:
                    if atom_type != b"ftyp":
                        return False, "not_mp4"
                    payload_len = min(atom["size"] - atom["header_len"], max_bytes - offset - atom["header_len"])
                    if payload_len < 4:
                        return False, "not_mp4"
                    payload = handle.read(payload_len)
                    if len(payload) < 4:
                        return False, "not_mp4"
                    major = payload[:4]
                    brands = {major}
                    for i in range(8, len(payload) - 3, 4):
                        brands.add(payload[i:i + 4])
                    if not (brands & ALLOWED_FTYP_BRANDS):
                        return False, "not_mp4"
                    saw_ftyp = True
                else:
                    if not saw_ftyp:
                        return False, "not_mp4"
                    if atom_type == b"moov":
                        saw_moov = True
                        if not saw_mdat:
                            moov_before_mdat = True
                    elif atom_type == b"mdat":
                        saw_mdat = True
                offset = atom["end"]
            if not saw_ftyp or not saw_moov or not saw_mdat:
                return False, "not_mp4"
            if not moov_before_mdat:
                return False, "no_fast_start"
            return True, "accepted"
    except OSError:
        return False, "not_mp4"


def validate_video_file(path, *, declared_name=None, max_bytes=8 * 1024 * 1024, max_boxes=64):
    """Validate upload/container rules. Returns (ok, reason_code)."""
    if declared_name is not None:
        lower = str(declared_name).lower()
        if not lower.endswith(".mp4") or lower.count(".") != 1:
            return False, "not_mp4"
    return probe_mp4(path, max_bytes=max_bytes, max_boxes=max_boxes)


def _insert_row(connection, *, video_id, title, performer, filename, status, reason, file_size,
                source_kind, sort_order=0, visible=0, fast_start=0):
    """Single insert path for ingest rows; rejected rows always start hidden."""
    connection.execute(
        "INSERT INTO videos(id,title,performer,stored_filename,sort_order,visible,fast_start,added_at,"
        " ingest_status,ingest_reason,file_size_bytes,source_kind)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            video_id, title, performer, filename, int(sort_order), int(visible), int(fast_start),
            _utc_now(), status, reason, int(file_size), source_kind,
        ),
    )


def _utc_now():
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()


def _cleanup_temp(path):
    try:
        Path(path).unlink()
    except FileNotFoundError:
        return
    except OSError:
        return


def _stream_to_temp(src_stream, temp_path, *, chunk_size, max_bytes, budget_limit, used_bytes):
    written = 0
    fd = os.open(temp_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    limit_hit = None
    try:
        with os.fdopen(fd, "wb") as handle:
            while True:
                chunk = src_stream.read(chunk_size)
                if not chunk:
                    break
                remaining_file = max_bytes - written
                remaining_budget = budget_limit - used_bytes - written
                allowed = min(len(chunk), max(0, remaining_file), max(0, remaining_budget))
                if allowed > 0:
                    handle.write(chunk[:allowed])
                    written += allowed
                if written >= max_bytes and len(chunk) > allowed:
                    limit_hit = "oversize"
                    break
                if used_bytes + written >= budget_limit and len(chunk) > allowed:
                    limit_hit = "budget_exceeded"
                    break
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        _cleanup_temp(temp_path)
        raise
    return written, limit_hit


def _ingest_common(*, connection, temp_path, final_path, title, performer, sort_order, source_kind,
                   reason, file_size, visible, fast_start, status):
    video_id = uuid.uuid4().hex
    stored_name = _validate_storage_name(final_path.name)
    os.replace(temp_path, final_path)
    connection.execute("BEGIN IMMEDIATE")
    _insert_row(
        connection, video_id=video_id, title=title, performer=performer, filename=stored_name,
        status=status, reason=reason, file_size=file_size, source_kind=source_kind,
        sort_order=sort_order, visible=visible, fast_start=fast_start,
    )
    connection.commit()
    return {
        "ok": status == "accepted" and bool(visible) and bool(fast_start),
        "video_id": video_id,
        "reason": reason,
        "stored_filename": stored_name,
        "file_size_bytes": int(file_size),
    }


def ingest_upload(*, config, db_path, src_stream, declared_name, title, performer="", sort_order=0):
    root = Path(config["VIDEO_ROOT"])
    root.mkdir(parents=True, exist_ok=True)
    max_bytes = _config_int(config, "MAX_UPLOAD_BYTES", 2 * 1024 * 1024 * 1024)
    budget = _config_int(config, "VIDEO_LIBRARY_BUDGET_BYTES", 40 * 1024 * 1024 * 1024)
    chunk_size = _config_int(config, "UPLOAD_CHUNK_SIZE", 64 * 1024)
    probe_max_bytes = _config_int(config, "MP4_PROBE_MAX_BYTES", 8 * 1024 * 1024)
    probe_max_boxes = _config_int(config, "MP4_PROBE_MAX_BOXES", 64)

    safe_title = str(title or "").strip()
    if not safe_title:
        raise IngestError("invalid_metadata")
    safe_performer = str(performer or "").strip()
    lower_name = str(declared_name or "").lower()
    if not lower_name.endswith(".mp4") or lower_name.count(".") != 1:
        raise IngestError("not_mp4")

    with UPLOAD_LOCK:
        temp_path = _temp_path(root)
        written, limit_hit = _stream_to_temp(
            src_stream, temp_path, chunk_size=chunk_size, max_bytes=max_bytes,
            budget_limit=budget, used_bytes=video_storage_used_bytes(root),
        )
        final_path = _ensure_inside_root(root, root / _new_opaque_name())
        connection = connect(db_path)
        try:
            if limit_hit is not None:
                result = _ingest_common(
                    connection=connection, temp_path=temp_path, final_path=final_path,
                    title=safe_title, performer=safe_performer, sort_order=sort_order,
                    source_kind="upload", reason=limit_hit, file_size=written,
                    visible=0, fast_start=0, status="rejected",
                )
                result["ok"] = False
                return result

            ok, reason = validate_video_file(
                temp_path, declared_name=declared_name,
                max_bytes=probe_max_bytes, max_boxes=probe_max_boxes,
            )
            status = "accepted" if ok else "rejected"
            ingest_reason = "accepted" if ok else reason
            result = _ingest_common(
                connection=connection, temp_path=temp_path, final_path=final_path,
                title=safe_title, performer=safe_performer, sort_order=sort_order,
                source_kind="upload", reason=ingest_reason, file_size=written,
                visible=0, fast_start=0, status=status,
            )
            result["ok"] = False
            return result
        except Exception:
            connection.rollback()
            _cleanup_temp(temp_path)
            raise
        finally:
            connection.close()


def ingest_existing_file(*, config, db_path, source_path, title, performer="", sort_order=0):
    """Manual recovery ingest through shared validator; copies file into opaque VIDEO_ROOT name."""
    root = Path(config["VIDEO_ROOT"])
    root.mkdir(parents=True, exist_ok=True)
    max_bytes = _config_int(config, "MAX_UPLOAD_BYTES", 2 * 1024 * 1024 * 1024)
    budget = _config_int(config, "VIDEO_LIBRARY_BUDGET_BYTES", 40 * 1024 * 1024 * 1024)
    chunk_size = _config_int(config, "UPLOAD_CHUNK_SIZE", 64 * 1024)
    probe_max_bytes = _config_int(config, "MP4_PROBE_MAX_BYTES", 8 * 1024 * 1024)
    probe_max_boxes = _config_int(config, "MP4_PROBE_MAX_BOXES", 64)

    safe_title = str(title or "").strip()
    if not safe_title:
        raise IngestError("invalid_metadata")
    source = Path(source_path)
    if not source.is_file():
        raise IngestError("not_mp4")

    with UPLOAD_LOCK:
        used = video_storage_used_bytes(root)
        try:
            size = source.stat().st_size
        except OSError as exc:
            raise IngestError("not_mp4") from exc
        temp_path = _temp_path(root)
        written, limit_hit = 0, None
        with source.open("rb") as src:
            written, limit_hit = _stream_to_temp(
                src, temp_path, chunk_size=chunk_size, max_bytes=max_bytes,
                budget_limit=budget, used_bytes=used,
            )
        final_path = _ensure_inside_root(root, root / _new_opaque_name())
        connection = connect(db_path)
        try:
            if limit_hit is not None:
                result = _ingest_common(
                    connection=connection, temp_path=temp_path, final_path=final_path,
                    title=safe_title, performer=str(performer or ""), sort_order=sort_order,
                    source_kind="recovery", reason=limit_hit, file_size=written,
                    visible=0, fast_start=0, status="rejected",
                )
                result["ok"] = False
                return result
            ok, reason = validate_video_file(
                temp_path, declared_name=final_path.name,
                max_bytes=probe_max_bytes, max_boxes=probe_max_boxes,
            )
            status = "accepted" if ok else "rejected"
            result = _ingest_common(
                connection=connection, temp_path=temp_path, final_path=final_path,
                title=safe_title, performer=str(performer or ""), sort_order=sort_order,
                source_kind="recovery", reason="accepted" if ok else reason, file_size=written,
                visible=0, fast_start=0, status=status,
            )
            result["ok"] = False
            return result
        except Exception:
            connection.rollback()
            _cleanup_temp(temp_path)
            raise
        finally:
            connection.close()


def stage_video_file(*, config, src_stream, declared_name, used_bytes=0):
    """Stream and fully validate a replacement file; no database mutation on any path."""
    root = Path(config["VIDEO_ROOT"])
    root.mkdir(parents=True, exist_ok=True)
    max_bytes, budget, chunk_size, probe_bytes, probe_boxes = _config_limits(config)
    lower_name = str(declared_name or "").lower()
    if not lower_name.endswith(".mp4") or lower_name.count(".") != 1:
        raise IngestError("not_mp4")
    temp_path = _temp_path(root)
    written, limit_hit = _stream_to_temp(
        src_stream, temp_path, chunk_size=chunk_size, max_bytes=max_bytes,
        budget_limit=budget, used_bytes=used_bytes,
    )
    if limit_hit is not None:
        _cleanup_temp(temp_path)
        raise IngestError(limit_hit)
    ok, reason = validate_video_file(
        temp_path, declared_name=declared_name, max_bytes=probe_bytes, max_boxes=probe_boxes,
    )
    if not ok:
        _cleanup_temp(temp_path)
        raise IngestError(reason)
    return temp_path, written


def publish_video(*, config, db_path, video_id):
    """Set visible/fast_start only for a conforming, accepted ingest."""
    root = Path(config["VIDEO_ROOT"])
    _, _, _, probe_bytes, probe_boxes = _config_limits(config)
    with UPLOAD_LOCK:
        connection = connect(db_path)
        try:
            row = connection.execute(
                "SELECT stored_filename, source_kind, ingest_status, ingest_reason FROM videos WHERE id=?",
                (video_id,),
            ).fetchone()
            if row is None:
                raise IngestError("not_found")
            if row["ingest_status"] != "accepted" or row["ingest_reason"] != "accepted":
                raise IngestError("not_conforming")
            path = stored_file_path(root, row["stored_filename"], row["source_kind"])
            if path is None:
                raise IngestError("not_conforming")
            ok, reason = validate_video_file(
                path, declared_name=row["stored_filename"], max_bytes=probe_bytes, max_boxes=probe_boxes,
            )
            if not ok:
                raise IngestError(reason)
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                "UPDATE videos SET visible=1, fast_start=1 WHERE id=? "
                "AND ingest_status='accepted' AND ingest_reason='accepted'",
                (video_id,),
            )
            if not cursor.rowcount:
                connection.rollback()
                raise IngestError("not_conforming")
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()


def delete_video_file(*, config, db_path, video_id):
    """Delete the row and only an owned opaque file; legacy files are never removed."""
    root = Path(config["VIDEO_ROOT"])
    with UPLOAD_LOCK:
        connection = connect(db_path)
        try:
            row = connection.execute(
                "SELECT stored_filename, source_kind FROM videos WHERE id=?", (video_id,)
            ).fetchone()
            if row is None:
                raise IngestError("not_found")
            path = stored_file_path(root, row["stored_filename"], row["source_kind"])
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute("DELETE FROM videos WHERE id=?", (video_id,))
            if not cursor.rowcount:
                connection.rollback()
                raise IngestError("not_found")
            connection.commit()
            if path is not None:
                try:
                    path.unlink()
                except OSError:
                    pass
            return path is not None
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()


def commit_replacement(*, config, db_path, video_id, temp_path, file_size, old_path):
    """Swap metadata to a validated opaque file under lock; remove the old file after commit."""
    root = Path(config["VIDEO_ROOT"])
    with UPLOAD_LOCK:
        connection = connect(db_path)
        try:
            row = connection.execute(
                "SELECT source_kind FROM videos WHERE id=?", (video_id,)
            ).fetchone()
            if row is None or row["source_kind"] not in ("upload", "recovery"):
                raise IngestError("not_replaceable")
            final_path = _ensure_inside_root(root, root / _new_opaque_name())
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                "UPDATE videos SET stored_filename=?, file_size_bytes=?, ingest_status='accepted',"
                " ingest_reason='accepted' WHERE id=? AND source_kind IN ('upload','recovery')",
                (final_path.name, int(file_size), video_id),
            )
            if not cursor.rowcount:
                connection.rollback()
                raise IngestError("not_replaceable")
            os.replace(temp_path, final_path)
            connection.commit()
            if old_path is not None and old_path != final_path:
                try:
                    old_path.unlink()
                except OSError:
                    pass
            return final_path.name
        except Exception:
            connection.rollback()
            _cleanup_temp(temp_path)
            raise
        finally:
            connection.close()
