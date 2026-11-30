"""Admin-managed promotions with a validity window and optional media image."""
import mimetypes, secrets
from datetime import datetime, timezone
from pathlib import Path
from flask import Blueprint, Response, abort, current_app, redirect, render_template, request, session, url_for
from .admin import gate
from .auth import csrf_required
from .db import connect

bp = Blueprint("promotions", __name__)
bp.before_request(gate)

def _now(): return datetime.now(timezone.utc).isoformat()

def _visible(db_path, now=None):
    now = now or _now()
    connection = connect(db_path)
    try: return connection.execute(
        "SELECT id,title,body,image_path FROM promotions WHERE active=1 AND"
        " (valid_from IS NULL OR valid_from<=?) AND (valid_until IS NULL OR valid_until>=?) ORDER BY sort_order,updated_at",
        (now, now)).fetchall()
    finally: connection.close()

def _all(db_path):
    connection = connect(db_path)
    try: return connection.execute("SELECT * FROM promotions ORDER BY sort_order,updated_at").fetchall()
    finally: connection.close()

def _form():
    form = request.form
    title, body = form.get("title", "").strip(), form.get("body", "").strip()
    if not title or not body: abort(400)
    image = form.get("image", "").strip() or None
    if image and (Path(image).name != image or image in (".", "..")): abort(400)
    order = form.get("sort_order", "0").strip()
    if not order.lstrip("-").isdigit(): abort(400)
    return (title, body, image, form.get("valid_from", "").strip() or None,
            form.get("valid_until", "").strip() or None, int(bool(form.get("active"))), int(order))

@bp.route("/promotions")
def public_list():
    return render_template("promotions.html", promotions=_visible(current_app.config["DB_PATH"]))

@bp.route("/admin/promotions")
def admin_list():
    return render_template("promotions.html", promotions=_all(current_app.config["DB_PATH"]), admin=True, csrf_token=session.get("csrf_token", ""))

@bp.route("/admin/promotions", methods=["POST"])
@bp.route("/admin/promotions/<promotion_id>", methods=["POST"])
@csrf_required
def save_promotion(promotion_id=None):
    values = _form()
    connection = connect(current_app.config["DB_PATH"])
    try:
        if promotion_id:
            cursor = connection.execute("UPDATE promotions SET title=?,body=?,image_path=?,valid_from=?,"
                "valid_until=?,active=?,sort_order=?,updated_at=?,updated_by='admin' WHERE id=?",
                (*values, _now(), promotion_id))
        else:
            promotion_id = secrets.token_hex(8)
            cursor = connection.execute("INSERT INTO promotions(id,title,body,image_path,valid_from,"
                "valid_until,active,sort_order,created_at,updated_at,updated_by) VALUES (?,?,?,?,?,?,?,?,?,?,'admin')",
                (promotion_id, *values, _now(), _now()))
        if not cursor.rowcount: abort(404)
        connection.commit()
    finally: connection.close()
    return redirect(url_for("promotions.admin_list"))

@bp.route("/admin/promotions/<promotion_id>/delete", methods=["POST"])
@csrf_required
def delete_promotion(promotion_id):
    connection = connect(current_app.config["DB_PATH"])
    try:
        cursor = connection.execute("DELETE FROM promotions WHERE id=?", (promotion_id,))
        if not cursor.rowcount: abort(404)
        connection.commit()
    finally: connection.close()
    return redirect(url_for("promotions.admin_list"))

@bp.route("/media/<path:image_name>")
def image(image_name):
    root = Path(current_app.config["MEDIA_ROOT"]).resolve()
    candidate = (root / image_name).resolve()
    try: candidate.relative_to(root)
    except ValueError: abort(404)
    if not candidate.is_file(): abort(404)
    mimetype = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
    return Response(candidate.read_bytes(), mimetype=mimetype, headers={"X-Content-Type-Options": "nosniff"})

def init_app(app): app.register_blueprint(bp)
