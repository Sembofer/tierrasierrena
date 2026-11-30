from pathlib import Path

DEFAULTS = {
    "BIND_HOST": "192.168.1.50", "BIND_PORT": "8000",
    "VIDEO_ROOT": "data/videos", "MEDIA_ROOT": "data/media",
    "WHATSAPP_NUMBER": "5210000000000", "DB_PATH": "data/tierrasierrena.db",
    "BACKUP_DIR": "data/backups", "SESSION_SECRET": "",
}

def load_config(path=None, overrides=None):
    config = dict(DEFAULTS)
    if path:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
                continue
            key, value = line.split(":", 1)
            key = key.strip()
            if key in config:
                config[key] = value.strip().strip("'\"")
    if overrides:
        config.update(overrides)
    return config
