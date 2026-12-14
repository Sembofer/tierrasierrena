# Deployment

Short production checklist for Tierra Sierrena. The app is a Flask service (`create_app()` in `app/__init__.py`) intended to run behind a reverse proxy on a trusted host/network.

## Pre-deploy checklist

- **Set a real session secret.** Provide a long random `SESSION_SECRET` via the environment file (see `deploy/tierrasierrena.env.example`). Do not leave it empty and do not commit secrets.
- **Enable secure cookies behind HTTPS.** Set `SESSION_COOKIE_SECURE: true` in `config.yaml` (or via config override) only when the site is served over HTTPS through a TLS-terminating reverse proxy. Keep it `false` for plain local/LAN HTTP.
- **Set real bind/contact values.** Configure `BIND_HOST` and `WHATSAPP_NUMBER` for the target environment. Bind the app to a local/private address when a reverse proxy fronts it.
- **Run behind a reverse proxy with TLS.** Terminate TLS at the proxy (nginx/Caddy/Traefik) and forward to the Flask service. Ensure the proxy preserves required headers and only exposes intended routes.
- **Protect runtime data.** Back up `data/tierrasierrena.db` (and WAL files as appropriate) and the `data/videos/` and `data/media/` directories. Store backups off-host.
- **Review file permissions.** The service user needs read access to the app and write access to `data/` (DB, backups, media/videos as used).

## systemd

A reference unit is provided at `deploy/tierrasierrena.service`.

1. Copy the app to the working directory referenced by the unit (default `/srv/tierrasierrena`) and create the virtualenv (`.venv`) with requirements installed.
2. Copy `deploy/tierrasierrena.env.example` to `/etc/tierrasierrena.env`, set real values, and restrict permissions (root-readable or service-user-readable).
3. Install/enable the unit:

```bash
sudo cp deploy/tierrasierrena.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now tierrasierrena.service
sudo systemctl status tierrasierrena.service
```

The unit loads `EnvironmentFile=-/etc/tierrasierrena.env` and runs:

```bash
flask --app 'app:create_app()' run --host ${BIND_HOST} --port ${BIND_PORT}
```

For higher concurrency/production hardening, place a WSGI server behind the reverse proxy; keep the same app factory (`app:create_app()`).

## Admin password / credential rotation

Admin credentials are stored in the SQLite database (`admin_credentials` table, PBKDF2-HMAC-SHA256 hash). The login endpoint is LAN/private-source gated.

To rotate the admin password, run a short one-off command on the host with access to the DB and project venv (set `DB_PATH` to the deployed database path):

```bash
/srv/tierrasierrena/.venv/bin/python - <<'PY'
from app.db import connect
from app.auth import set_password

conn = connect('/srv/tierrasierrena/data/tierrasierrena.db')
set_password(conn, 'REPLACE-WITH-NEW-STRONG-PASSWORD')
conn.close()
print('password updated')
PY
```

After rotation, verify login from an allowed private address. Consider also rotating `SESSION_SECRET` (sessions will be invalidated on restart with the new secret) if compromise is suspected.
