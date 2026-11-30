from flask import Flask

from . import auth, media
from .config import load_config

def create_app(config_path=None, overrides=None):
    config = load_config(config_path, overrides)
    app = Flask(__name__)
    app.config.update(config)
    app.config["SECRET_KEY"] = config["SESSION_SECRET"] or "dev-only-change-me"
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                      SESSION_COOKIE_SECURE=False)
    auth.init_app(app)
    media.init_app(app)
    return app
