from pathlib import Path

DEFAULTS = {
    "BIND_HOST": "192.168.1.50", "BIND_PORT": "8000",
    "VIDEO_ROOT": "data/videos", "MEDIA_ROOT": "data/media",
    "WHATSAPP_NUMBER": "5210000000000", "DB_PATH": "data/tierrasierrena.db",
    "BACKUP_DIR": "data/backups", "SESSION_SECRET": "",
    "MAX_UPLOAD_BYTES": 2 * 1024 * 1024 * 1024,
    "VIDEO_LIBRARY_BUDGET_BYTES": 40 * 1024 * 1024 * 1024,
    "UPLOAD_CHUNK_SIZE": 64 * 1024,
    "MP4_PROBE_MAX_BYTES": 8 * 1024 * 1024,
    "MP4_PROBE_MAX_BOXES": 64,
}


def _coerce_value(key, value):
    if key in DEFAULTS and isinstance(DEFAULTS[key], int):
        try:
            return int(value)
        except (TypeError, ValueError):
            return DEFAULTS[key]
    return value


def load_config(path=None, overrides=None):
    config = dict(DEFAULTS)
    if path:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
                continue
            key, value = line.split(":", 1)
            key = key.strip()
            if key in config:
                parsed = value.strip().strip("'\"")
                config[key] = _coerce_value(key, parsed)
    if overrides:
        for key, value in overrides.items():
            config[key] = _coerce_value(key, value) if key in DEFAULTS else value
    return config
