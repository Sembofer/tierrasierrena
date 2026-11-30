"""Admin video upload, curation, and storage accounting routes."""

from flask import (
    Blueprint,
    abort,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from .auth import csrf_required, is_private
from .db import admin_videos, connect, video_by_id
from .upload import (
    IngestError,
    commit_replacement,
    delete_video_file,
    ingest_upload,
    publish_video,
    stage_video_file,
    stored_file_path,
    video_storage_used_bytes,
)

bp = Blueprint("admin_upload", __name__, url_prefix="/admin")

STATUS_LABELS = {
    "accepted": "Aceptado",
    "rejected": "Rechazado",
    "legacy": "Anterior",
}
REASON_LABELS = {
    "accepted": "Aceptado",
    "oversize": "Tamaño excedido",
    "budget_exceeded": "Presupuesto excedido",
    "not_mp4": "Formato no válido",
    "no_fast_start": "Sin inicio rápido",
    "invalid_metadata": "Datos incompletos",
    "upload_failed": "No se pudo procesar",
}


def gate():
    if not request.path.startswith("/admin/"):
        return None
    if not is_private(request.remote_addr):
        abort(403)
    if not session.get("admin"):
        return redirect(url_for("admin.login"))


bp.before_request(gate)


def _reason_response(reason, status=400):
    return jsonify({"ok": False, "reason": reason}), status


@bp.route("/videos", methods=["GET"])
def video_list():
    connection = connect(current_app.config["DB_PATH"])
    try:
        videos = admin_videos(connection)
    finally:
        connection.close()
    used = video_storage_used_bytes(current_app.config["VIDEO_ROOT"])
    budget = int(current_app.config["VIDEO_LIBRARY_BUDGET_BYTES"])
    return render_template(
        "admin_videos.html",
        videos=videos,
        csrf_token=session.get("csrf_token", ""),
        used_bytes=used,
        budget_bytes=budget,
        available_bytes=max(0, budget - used),
        status_labels=STATUS_LABELS,
        reason_labels=REASON_LABELS,
    )


@bp.route("/videos/upload", methods=["POST"])
@csrf_required
def upload_video():
    upload = request.files.get("video")
    if upload is None or not upload.filename:
        return _reason_response("missing_file", 400)
    title = str(request.form.get("title", "")).strip()
    performer = str(request.form.get("performer", "")).strip()
    try:
        result = ingest_upload(
            config=current_app.config,
            db_path=current_app.config["DB_PATH"],
            src_stream=upload.stream,
            declared_name=upload.filename,
            title=title,
            performer=performer,
        )
    except IngestError as exc:
        return _reason_response(exc.reason_code, 400)
    except Exception:
        current_app.logger.exception("video ingest failed")
        return _reason_response("upload_failed", 400)

    status = 201 if result.get("reason") == "accepted" else 400
    return jsonify(
        {
            "ok": bool(result.get("reason") == "accepted"),
            "reason": result.get("reason", "upload_failed"),
            "video_id": result.get("video_id"),
        }
    ), status


@bp.route("/videos/<video_id>/publish", methods=["POST"])
@csrf_required
def publish(video_id):
    try:
        publish_video(
            config=current_app.config,
            db_path=current_app.config["DB_PATH"],
            video_id=video_id,
        )
    except IngestError as exc:
        return _reason_response(exc.reason_code, 400)
    except Exception:
        current_app.logger.exception("video publish failed")
        return _reason_response("publish_failed", 400)
    return jsonify({"ok": True, "reason": "published", "video_id": video_id})


@bp.route("/videos/<video_id>/delete", methods=["POST"])
@csrf_required
def delete(video_id):
    try:
        delete_video_file(
            config=current_app.config,
            db_path=current_app.config["DB_PATH"],
            video_id=video_id,
        )
    except IngestError as exc:
        return _reason_response(exc.reason_code, 400)
    except Exception:
        current_app.logger.exception("video delete failed")
        return _reason_response("delete_failed", 400)
    return jsonify({"ok": True, "reason": "deleted", "video_id": video_id})


@bp.route("/videos/<video_id>/replace", methods=["POST"])
@csrf_required
def replace(video_id):
    connection = connect(current_app.config["DB_PATH"])
    try:
        row = video_by_id(connection, video_id)
    finally:
        connection.close()
    if row is None or row["source_kind"] not in ("upload", "recovery"):
        return _reason_response("not_replaceable", 400)
    upload = request.files.get("video")
    if upload is None or not upload.filename:
        return _reason_response("missing_file", 400)

    root = current_app.config["VIDEO_ROOT"]
    old_path = stored_file_path(root, row["stored_filename"], row["source_kind"])
    old_size = old_path.stat().st_size if old_path is not None else int(row["file_size_bytes"] or 0)
    try:
        temp_path, written = stage_video_file(
            config=current_app.config,
            src_stream=upload.stream,
            declared_name=upload.filename,
            used_bytes=max(0, video_storage_used_bytes(root) - old_size),
        )
        commit_replacement(
            config=current_app.config,
            db_path=current_app.config["DB_PATH"],
            video_id=video_id,
            temp_path=temp_path,
            file_size=written,
            old_path=old_path,
        )
    except IngestError as exc:
        return _reason_response(exc.reason_code, 400)
    except Exception:
        current_app.logger.exception("video replacement failed")
        return _reason_response("replace_failed", 400)
    return jsonify({"ok": True, "reason": "replaced", "video_id": video_id})


def init_app(app):
    app.register_blueprint(bp)
