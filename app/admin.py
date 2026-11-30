"""Login-gated admin event CRUD; every POST requires a valid CSRF token."""
import secrets
from datetime import datetime, timezone
from flask import Blueprint, abort, current_app, redirect, render_template, request, session, url_for
from .auth import csrf_required, is_private
from .db import connect

bp = Blueprint("admin_calendar", __name__, url_prefix="/admin")
STATUSES = ("draft", "published", "cancelled")

def _now(): return datetime.now(timezone.utc).isoformat()

def gate():
    if not request.path.startswith("/admin/"): return None
    if not is_private(request.remote_addr): abort(403)
    if not session.get("admin"): return redirect(url_for("admin.login"))

bp.before_request(gate)

def _events():
    connection = connect(current_app.config["DB_PATH"])
    try: return connection.execute("SELECT * FROM events ORDER BY starts_at").fetchall()
    finally: connection.close()

def _form():
    status = request.form.get("status", "draft")
    if status not in STATUSES or not request.form.get("title") or not request.form.get("starts_at"): abort(400)
    return (request.form["title"].strip(), request.form.get("description", "").strip(),
            request.form["starts_at"].strip(), request.form.get("ends_at", "").strip() or None,
            request.form.get("location", "").strip() or None, status)

@bp.route("/")
def dashboard():
    from .reservations import pending_reservations
    return render_template("admin_calendar.html", events=_events(), reservations=pending_reservations(),
                           csrf_token=session.get("csrf_token", ""))

@bp.route("/events", methods=["POST"])
@bp.route("/events/<event_id>", methods=["POST"])
@csrf_required
def save_event(event_id=None):
    values = _form()
    connection = connect(current_app.config["DB_PATH"])
    try:
        if event_id:
            cursor = connection.execute("UPDATE events SET title=?,description=?,starts_at=?,ends_at=?,location=?,status=?,updated_at=? WHERE id=?", (*values, _now(), event_id))
        else:
            event_id = secrets.token_hex(8)
            cursor = connection.execute("INSERT INTO events(id,title,description,starts_at,ends_at,location,status,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)", (event_id, *values, _now(), _now()))
        if not cursor.rowcount: abort(404)
        connection.commit()
    finally: connection.close()
    return redirect(url_for("admin_calendar.dashboard"))

@bp.route("/events/<event_id>/<action>", methods=["POST"])
@csrf_required
def change_event(event_id, action):
    connection = connect(current_app.config["DB_PATH"])
    try:
        if action == "publish":
            cursor = connection.execute("UPDATE events SET status='published',updated_at=? WHERE id=?", (_now(), event_id))
        elif action == "delete":
            connection.execute("UPDATE reservations SET event_id=NULL WHERE event_id=?", (event_id,))
            cursor = connection.execute("DELETE FROM events WHERE id=?", (event_id,))
        else: abort(404)
        if not cursor.rowcount: abort(404)
        connection.commit()
    finally: connection.close()
    return redirect(url_for("admin_calendar.dashboard"))

def init_app(app): app.register_blueprint(bp)
