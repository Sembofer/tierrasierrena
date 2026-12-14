from pathlib import Path

from flask import Flask

from . import admin, admin_upload, auth, comments, media, promotions, public, reservations
from .config import load_config

ROOT = Path(__file__).resolve().parent.parent


def create_app(config_path=None, overrides=None):
    config = load_config(config_path, overrides)
    app = Flask(__name__, template_folder=str(ROOT / "templates"),
                static_folder=str(ROOT / "static"))
    app.config.update(config)
    app.config["SECRET_KEY"] = config["SESSION_SECRET"] or "dev-only-change-me"
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=bool(config.get("SESSION_COOKIE_SECURE", False)),
    )
    auth.init_app(app)
    media.init_app(app)
    public.init_app(app)
    admin.init_app(app)
    admin_upload.init_app(app)
    reservations.init_app(app)
    promotions.init_app(app)
    comments.init_app(app)
    return app
