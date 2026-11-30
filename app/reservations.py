"""Booking requests prepared for WhatsApp; approvals block dates atomically."""
import secrets
from datetime import datetime, timezone
from urllib.parse import quote
from flask import Blueprint, abort, current_app, redirect, render_template, request, session, url_for
from .admin import gate
from .auth import check_csrf, csrf_required
from .db import connect

bp = Blueprint("reservations", __name__)
bp.before_request(gate)

def _now(): return datetime.now(timezone.utc).isoformat()
def _day(value): return value[:10]

def _wa_link(row, number):
    text = (f"Hola, quiero reservar para {row['client_name']} el {row['requested_start']}"
            f" hasta {row['requested_end']}. {row['message'] or ''}").strip()
    return f"https://wa.me/{number}?text={quote(text)}"

def _blocked():
    connection = connect(current_app.config["DB_PATH"])
    try: return [row["date"] for row in connection.execute("SELECT date FROM date_locks ORDER BY date")]
    finally: connection.close()

def _context(**extra):
    context = {"csrf_token": session.get("csrf_token", ""), "whatsapp_number": current_app.config["WHATSAPP_NUMBER"], "blocked": _blocked()}
    context.update(extra)
    return context

def pending_reservations():
    connection = connect(current_app.config["DB_PATH"])
    try: return connection.execute("SELECT id,client_name,requested_start,requested_end FROM reservations WHERE status='pending' ORDER BY requested_start").fetchall()
    finally: connection.close()

def _change(db_path, reservation_id, status, decided_by, lock):
    connection = connect(db_path)
    try:
        connection.execute("BEGIN IMMEDIATE")
        sql = ("SELECT requested_start FROM reservations WHERE id=? AND status='pending'" if lock else "SELECT id FROM reservations WHERE id=?")
        row = connection.execute(sql, (reservation_id,)).fetchone()
        if row is None: connection.rollback(); return False
        if lock:
            day = _day(row["requested_start"])
            if connection.execute("SELECT 1 FROM date_locks WHERE date=?", (day,)).fetchone(): connection.rollback(); return False
            connection.execute("INSERT INTO date_locks(date,reservation_id) VALUES (?,?)", (day, reservation_id))
        else: connection.execute("DELETE FROM date_locks WHERE reservation_id=?", (reservation_id,))
        connection.execute("UPDATE reservations SET status=?,decided_at=?,decided_by=? WHERE id=?", (status, _now(), decided_by, reservation_id))
        connection.commit(); return True
    finally: connection.close()

def approve(db_path, reservation_id, decided_by="admin"): return _change(db_path, reservation_id, "confirmed", decided_by, True)
def cancel(db_path, reservation_id, decided_by="admin"): return _change(db_path, reservation_id, "cancelled", decided_by, False)

@bp.route("/booking", methods=["GET"])
@bp.route("/booking/<reservation_id>", methods=["GET"])
def booking_page(reservation_id=None):
    if "csrf_token" not in session: session["csrf_token"] = secrets.token_urlsafe(32)
    if not reservation_id: return render_template("booking.html", **_context())
    connection = connect(current_app.config["DB_PATH"])
    try: row = connection.execute("SELECT * FROM reservations WHERE id=?", (reservation_id,)).fetchone()
    finally: connection.close()
    if row is None: abort(404)
    return render_template("booking.html", **_context(reservation=row, wa_url=_wa_link(row, current_app.config["WHATSAPP_NUMBER"])))

@bp.route("/booking", methods=["POST"])
def create_booking():
    form = request.form
    if not check_csrf(form.get("csrf_token", ""), session.get("csrf_token", "")): abort(400)
    if not all(form.get(key, "").strip() for key in ("client_name", "email", "requested_start", "requested_end")): abort(400)
    if _day(form["requested_start"].strip()) in _blocked(): return render_template("booking.html", **_context(error="Esa fecha no está disponible.")), 409
    reservation_id = secrets.token_hex(8)
    connection = connect(current_app.config["DB_PATH"])
    try:
        connection.execute("INSERT INTO reservations(id,requested_start,requested_end,client_name,email,phone,message,status,created_at) VALUES (?,?,?,?,?,?,?,'pending',?)",
                           (reservation_id, form["requested_start"].strip(), form["requested_end"].strip(), form["client_name"].strip(), form["email"].strip(), form.get("phone", "").strip() or None, form.get("message", "").strip() or None, _now()))
        connection.commit()
    finally: connection.close()
    return redirect(url_for("reservations.booking_page", reservation_id=reservation_id))

@bp.route("/admin/reservations/<reservation_id>/<action>", methods=["POST"])
@csrf_required
def decide(reservation_id, action):
    if action not in ("approve", "cancel"): abort(404)
    path = current_app.config["DB_PATH"]
    changed = approve(path, reservation_id) if action == "approve" else cancel(path, reservation_id)
    if not changed: abort(409 if action == "approve" else 404)
    return redirect(url_for("admin_calendar.dashboard"))

def init_app(app): app.register_blueprint(bp)
