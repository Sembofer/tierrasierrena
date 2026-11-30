"""General guestbook; comments stay hidden until an admin approves them."""
import secrets
from datetime import datetime, timezone
from flask import Blueprint, abort, current_app, redirect, render_template, request, session, url_for
from .admin import gate
from .auth import check_csrf, csrf_required
from .db import connect

bp = Blueprint("comments", __name__)
bp.before_request(gate)

def _now(): return datetime.now(timezone.utc).isoformat()

def _comments(db_path, approved_only=False):
    connection = connect(db_path)
    sql = "SELECT * FROM comments" + (" WHERE moderation_status='approved'" if approved_only else "") + " ORDER BY created_at,id"
    try: return connection.execute(sql).fetchall()
    finally: connection.close()

@bp.route("/guestbook")
def guestbook():
    if "csrf_token" not in session: session["csrf_token"] = secrets.token_urlsafe(32)
    return render_template("guestbook.html", comments=_comments(current_app.config["DB_PATH"], True), csrf_token=session["csrf_token"])

@bp.route("/guestbook", methods=["POST"])
def submit():
    form = request.form
    if not check_csrf(form.get("csrf_token", ""), session.get("csrf_token", "")): abort(400)
    author, body = form.get("author_name", "").strip(), form.get("body", "").strip()
    if not author or not body: abort(400)
    connection = connect(current_app.config["DB_PATH"])
    try:
        connection.execute(
            "INSERT INTO comments(id,author_name,body,moderation_status,created_at) VALUES (?,?,?,'pending',?)",
            (secrets.token_hex(8), author, body, _now()))
        connection.commit()
    finally: connection.close()
    return redirect(url_for("comments.guestbook"))

@bp.route("/admin/comments")
def moderation():
    return render_template("guestbook.html", comments=_comments(current_app.config["DB_PATH"]),
                           admin=True, csrf_token=session.get("csrf_token", ""))

@bp.route("/admin/comments/<comment_id>/<action>", methods=["POST"])
@csrf_required
def decide(comment_id, action):
    if action not in ("approve", "reject"): abort(404)
    connection = connect(current_app.config["DB_PATH"])
    try:
        cursor = connection.execute("UPDATE comments SET moderation_status=?,moderated_at=?,moderated_by='admin'"
            " WHERE id=? AND moderation_status='pending'",
            ("approved" if action == "approve" else "rejected", _now(), comment_id))
        if not cursor.rowcount: abort(409)
        connection.commit()
    finally: connection.close()
    return redirect(url_for("comments.moderation"))

def init_app(app): app.register_blueprint(bp)
