import hashlib, hmac, ipaddress, secrets
from datetime import datetime, timezone
from functools import wraps

from flask import Blueprint, abort, current_app, redirect, request, session

from .db import connect

ITERATIONS = 200_000
bp = Blueprint("admin", __name__, url_prefix="/admin")

TAILSCALE_CGNAT = ipaddress.ip_network("100.64.0.0/10")


def is_private(peer):
    try:
        ip = ipaddress.ip_address(peer)
    except (TypeError, ValueError):
        return False
    return ip.is_private or ip.is_loopback or ip in TAILSCALE_CGNAT

def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt}${digest.hex()}"

def verify_password(stored, password):
    try:
        algorithm, iterations, salt, digest = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations))
        return hmac.compare_digest(candidate.hex(), digest)
    except (AttributeError, ValueError):
        return False

def new_csrf_token():
    return secrets.token_urlsafe(32)

def check_csrf(presented, expected):
    return bool(expected) and hmac.compare_digest(str(presented), str(expected))

def set_password(connection, password):
    connection.execute(
        "INSERT INTO admin_credentials(id,password_hash,updated_at) VALUES (1,?,?)"
        " ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash,"
        " updated_at=excluded.updated_at",
        (hash_password(password), datetime.now(timezone.utc).isoformat()),
    )
    connection.commit()

def csrf_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            abort(401)
        if not check_csrf(request.form.get("csrf_token", ""), session.get("csrf_token", "")):
            abort(400)
        return view(*args, **kwargs)
    return wrapped

@bp.before_request
def lan_only():
    if not is_private(request.remote_addr):
        abort(403)

@bp.route("/login", methods=["GET", "POST"])
def login():
    if "csrf_token" not in session:
        session["csrf_token"] = new_csrf_token()
    if request.method == "GET":
        token = session["csrf_token"]
        return (f"<form method='post'><input name='password' type='password'"
                f" placeholder='Contraseña'><input name='csrf_token' type='hidden'"
                f" value='{token}'><button type='submit'>Iniciar sesión</button></form>")
    if not check_csrf(request.form.get("csrf_token", ""), session["csrf_token"]):
        abort(400)
    connection = connect(current_app.config["DB_PATH"])
    row = connection.execute("SELECT password_hash FROM admin_credentials WHERE id=1").fetchone()
    connection.close()
    if not row or not verify_password(row["password_hash"], request.form.get("password", "")):
        return "Credenciales incorrectas", 401
    session["admin"] = True
    return redirect("/admin/")

def init_app(app):
    app.register_blueprint(bp)
