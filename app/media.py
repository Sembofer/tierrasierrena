"""Byte-range streaming for curated videos addressed by opaque ID."""

from pathlib import Path

from flask import Blueprint, Response, abort, current_app, request

from .db import connect

CHUNK_SIZE = 64 * 1024
bp = Blueprint("media", __name__)


def _resolve_video(video_id):
    """Map an opaque catalog ID to a file that stays inside the video root."""
    connection = connect(current_app.config["DB_PATH"])
    try:
        row = connection.execute(
            "SELECT stored_filename FROM videos WHERE id=? AND visible=1 AND fast_start=1",
            (video_id,),
        ).fetchone()
    finally:
        connection.close()
    if row is None:
        return None
    root = Path(current_app.config["VIDEO_ROOT"]).resolve()
    candidate = (root / row["stored_filename"]).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def _parse_range(header, size):
    """Return (start, end) for one satisfiable byte range, else None."""
    if not header.startswith("bytes="):
        return None
    spec = header[6:].strip()
    if "," in spec:
        return None
    start_text, separator, end_text = spec.partition("-")
    if not separator:
        return None
    if not start_text:
        if not end_text.isdigit():
            return None
        length = int(end_text)
        if length == 0:
            return None
        return max(0, size - length), size - 1
    if not start_text.isdigit() or (end_text and not end_text.isdigit()):
        return None
    start = int(start_text)
    end = int(end_text) if end_text else size - 1
    if start >= size or start > end:
        return None
    return start, min(end, size - 1)


def _stream(path, start, length):
    with path.open("rb") as handle:
        handle.seek(start)
        remaining = length
        while remaining > 0:
            chunk = handle.read(min(CHUNK_SIZE, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


@bp.route("/v/<video_id>")
def serve(video_id):
    path = _resolve_video(video_id)
    if path is None:
        abort(404)
    size = path.stat().st_size
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Type": "video/mp4",
        "X-Content-Type-Options": "nosniff",
    }
    header = request.headers.get("Range")
    if header is None:
        headers["Content-Length"] = str(size)
        return Response(_stream(path, 0, size), status=200, headers=headers)
    parsed = _parse_range(header, size)
    if parsed is None:
        headers.update({"Content-Length": "0", "Content-Range": f"bytes */{size}"})
        return Response(b"", status=416, headers=headers)
    start, end = parsed
    length = end - start + 1
    headers.update({
        "Content-Length": str(length),
        "Content-Range": f"bytes {start}-{end}/{size}",
    })
    return Response(_stream(path, start, length), status=206, headers=headers)


def init_app(app):
    app.register_blueprint(bp)
