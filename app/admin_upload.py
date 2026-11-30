"""Admin video upload routes. Slice 1: guarded ingest only."""

from flask import Blueprint, abort, current_app, jsonify, redirect, request, session, url_for

from .auth import csrf_required, is_private
from .db import connect
from .upload import IngestError, ingest_upload

bp = Blueprint("admin_upload", __name__, url_prefix="/admin")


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
        return _reason_response("upload_failed", 400)

    status = 201 if result.get("reason") == "accepted" else 400
    return jsonify(
        {
            "ok": bool(result.get("reason") == "accepted"),
            "reason": result.get("reason", "upload_failed"),
            "video_id": result.get("video_id"),
        }
    ), status


def init_app(app):
    app.register_blueprint(bp)
