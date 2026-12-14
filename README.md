# Tierra Sierreña

Public website for the Tierra Sierreña band (Spanish-language MX site) with a LAN/admin area for managing videos, events, reservations, promotions, and comments. The app is a Flask server that serves curated media by opaque IDs and stores state in a local SQLite database.

## Requirements

- Python 3.10+ (CI runs on Python 3.12)
- `pip` and `venv`

## Setup

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Configuration

Runtime configuration is loaded from `config.yaml` (see `app/config.py` for defaults). Key settings:

- `BIND_HOST` / `BIND_PORT`: listen address/port for the Flask dev server or service.
- `WHATSAPP_NUMBER`: contact number used by the public reservation flow.
- `VIDEO_ROOT` / `MEDIA_ROOT`: directories for video and media files (relative to the project root by default).
- `DB_PATH` / `BACKUP_DIR`: SQLite database path and backup directory.
- `SESSION_SECRET`: Flask session secret. **Must be set to a long random value in production** (the app falls back to an insecure dev-only value when empty).
- `SESSION_COOKIE_SECURE`: set to `true` only when the app is served behind HTTPS/TLS termination (defaults to `false` for local/LAN HTTP).
- `MAX_UPLOAD_BYTES` / `VIDEO_LIBRARY_BUDGET_BYTES`: upload and library size limits.
- MP4 probe limits: `UPLOAD_CHUNK_SIZE`, `MP4_PROBE_MAX_BYTES`, `MP4_PROBE_MAX_BOXES`.

For production deployments, prefer setting secrets via the systemd environment file (see `deploy/tierrasierrena.env.example`) rather than committing them.

## Run (development)

```bash
.venv/bin/flask --app 'app:create_app()' run --host 127.0.0.1 --port 8000
```

Adjust `--host`/`--port` as needed. The admin area is intended for private/LAN access and enforces a private-source check.

## Tests

Run the unit test suite:

```bash
.venv/bin/python -m unittest discover -s tests
```

Run the byte-range streaming smoke test (uses `curl` and a temporary local server):

```bash
bash tests/smoke_range.sh
```

## Data layout

The `data/` directory holds runtime state (not committed as app code):

- `data/tierrasierrena.db`: SQLite database (WAL files may appear alongside it).
- `data/backups/`: database backups.
- `data/videos/`: curated video files served by opaque ID.
- `data/media/`: uploaded/generated media assets.

## Deployment

A reference systemd unit is provided at `deploy/tierrasierrena.service`. See `docs/DEPLOYMENT.md` for the production checklist (secrets, HTTPS cookie settings, reverse proxy/TLS, backups, and password rotation). An example environment file is provided at `deploy/tierrasierrena.env.example`.

## Branch workflow

- `main`: production-ready branch.
- `develop`: integration branch.
- Feature work: branch from `develop`, open a PR to `develop`.
- Release: merge `develop` into `main` when ready for production.
