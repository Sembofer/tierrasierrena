"""Public read-only pages: catalog, published calendar and video player."""

from pathlib import Path

from flask import Blueprint, Response, abort, current_app, render_template, url_for

from .db import connect, visible_videos

bp = Blueprint("public", __name__)


def _safe_file(filename):
    """Return a resolved path inside the video root, or None when unsafe/missing."""
    root = Path(current_app.config["VIDEO_ROOT"]).resolve()
    candidate = (root / filename).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def _catalog():
    connection = connect(current_app.config["DB_PATH"])
    try:
        rows = visible_videos(connection)
    finally:
        connection.close()
    videos = []
    for row in rows:
        if _safe_file(row["stored_filename"]) is None:
            continue
        poster = _safe_file(row["poster_filename"]) if row["poster_filename"] else None
        videos.append({
            "id": row["id"],
            "title": row["title"],
            "performer": row["performer"] or "",
            "watch_url": url_for("public.watch", video_id=row["id"]),
            "stream_url": url_for("media.serve", video_id=row["id"]),
            "poster_url": url_for("public.poster", video_id=row["id"]) if poster else None,
        })
    return videos


def _published_events():
    connection = connect(current_app.config["DB_PATH"])
    try:
        return connection.execute(
            "SELECT id, title, description, starts_at, ends_at, location FROM events "
            "WHERE status='published' ORDER BY starts_at"
        ).fetchall()
    finally:
        connection.close()


@bp.route("/")
def catalog():
    return render_template("catalog.html", videos=_catalog())


@bp.route("/calendar")
def calendar():
    return render_template(
        "calendar.html",
        events=_published_events(),
        whatsapp_number=current_app.config["WHATSAPP_NUMBER"],
    )


@bp.route("/watch/<video_id>")
def watch(video_id):
    video = next((item for item in _catalog() if item["id"] == video_id), None)
    if video is None:
        abort(404)
    return render_template("player.html", video=video)


@bp.route("/poster/<video_id>")
def poster(video_id):
    connection = connect(current_app.config["DB_PATH"])
    try:
        row = connection.execute(
            "SELECT poster_filename FROM videos "
            "WHERE id=? AND visible=1 AND fast_start=1",
            (video_id,),
        ).fetchone()
    finally:
        connection.close()
    if row is None or not row["poster_filename"]:
        abort(404)
    path = _safe_file(row["poster_filename"])
    if path is None:
        abort(404)
    return Response(
        path.read_bytes(),
        mimetype="image/jpeg",
        headers={"X-Content-Type-Options": "nosniff"},
    )


def init_app(app):
    app.register_blueprint(bp)
