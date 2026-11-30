import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos(
 id TEXT PRIMARY KEY, title TEXT NOT NULL, performer TEXT, stored_filename TEXT NOT NULL,
 poster_filename TEXT, sort_order INTEGER NOT NULL DEFAULT 0,
 visible INTEGER NOT NULL DEFAULT 0 CHECK(visible IN(0,1)), fast_start INTEGER NOT NULL DEFAULT 0 CHECK(fast_start IN(0,1)),
 added_at TEXT NOT NULL,
 ingest_status TEXT NOT NULL DEFAULT 'legacy',
 ingest_reason TEXT,
 file_size_bytes INTEGER NOT NULL DEFAULT 0,
 source_kind TEXT NOT NULL DEFAULT 'legacy');
CREATE TABLE IF NOT EXISTS events(
 id TEXT PRIMARY KEY, title TEXT NOT NULL, description TEXT, starts_at TEXT NOT NULL,
 ends_at TEXT, location TEXT, status TEXT NOT NULL CHECK(status IN('draft','published','cancelled')),
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reservations(
 id TEXT PRIMARY KEY, event_id TEXT REFERENCES events(id), requested_start TEXT NOT NULL,
 requested_end TEXT NOT NULL, client_name TEXT NOT NULL, email TEXT NOT NULL, phone TEXT, message TEXT,
 status TEXT NOT NULL CHECK(status IN('pending','confirmed','rejected','cancelled')),
 created_at TEXT NOT NULL, decided_at TEXT, decided_by TEXT);
CREATE TABLE IF NOT EXISTS date_locks(
 date TEXT PRIMARY KEY, reservation_id TEXT REFERENCES reservations(id));
CREATE TABLE IF NOT EXISTS promotions(
 id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL, image_path TEXT,
 valid_from TEXT, valid_until TEXT, active INTEGER NOT NULL DEFAULT 0 CHECK(active IN(0,1)),
 sort_order INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, updated_by TEXT);
CREATE TABLE IF NOT EXISTS comments(
 id TEXT PRIMARY KEY, author_name TEXT NOT NULL, body TEXT NOT NULL,
 moderation_status TEXT NOT NULL CHECK(moderation_status IN('pending','approved','rejected')),
 created_at TEXT NOT NULL, moderated_at TEXT, moderated_by TEXT);
CREATE TABLE IF NOT EXISTS admin_credentials(
 id INTEGER PRIMARY KEY CHECK(id=1), password_hash TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS admin_sessions(
 id TEXT PRIMARY KEY, csrf_token TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL);
"""

VIDEO_COLUMNS = {
    "ingest_status": "ALTER TABLE videos ADD COLUMN ingest_status TEXT NOT NULL DEFAULT 'legacy'",
    "ingest_reason": "ALTER TABLE videos ADD COLUMN ingest_reason TEXT",
    "file_size_bytes": "ALTER TABLE videos ADD COLUMN file_size_bytes INTEGER NOT NULL DEFAULT 0",
    "source_kind": "ALTER TABLE videos ADD COLUMN source_kind TEXT NOT NULL DEFAULT 'legacy'",
}

def connect(path):
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def _ensure_video_columns(connection, video_root=None):
    existing = {row["name"] for row in connection.execute("PRAGMA table_info(videos)")}
    missing = [name for name in VIDEO_COLUMNS if name not in existing]
    if not missing:
        return
    for name in missing:
        connection.execute(VIDEO_COLUMNS[name])
    if "file_size_bytes" in missing:
        rows = connection.execute("SELECT id, stored_filename FROM videos").fetchall()
        root = Path(video_root).resolve() if video_root else None
        for row in rows:
            size = 0
            if root is not None:
                try:
                    size = (root / row["stored_filename"]).resolve().stat().st_size
                except OSError:
                    size = 0
            connection.execute("UPDATE videos SET file_size_bytes=? WHERE id=?", (size, row["id"]))


def init_db(path, backup_dir=None, video_root=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    existed = path.exists()
    if existed and backup_dir is not None:
        backup_db(path, backup_dir)
    connection = connect(path)
    try:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.executescript(SCHEMA)
        if existed:
            _ensure_video_columns(connection, video_root=video_root)
        connection.commit()
    finally:
        connection.close()

def backup_db(path, backup_dir):
    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    target = backup_dir / f"tierrasierrena-{stamp}.db"
    source = sqlite3.connect(path)
    destination = sqlite3.connect(target)
    source.backup(destination)
    for connection in (source, destination):
        connection.close()
    return target

def register_video(
    connection,
    video_id,
    title,
    filename,
    fast_start,
    performer="",
    *,
    sort_order=0,
    visible=None,
    ingest_status="legacy",
    ingest_reason=None,
    file_size_bytes=0,
    source_kind="legacy",
):
    ready = int(bool(fast_start))
    visible_flag = ready if visible is None else int(bool(visible))
    connection.execute(
        "INSERT INTO videos(id,title,performer,stored_filename,sort_order,visible,fast_start,added_at,"
        " ingest_status,ingest_reason,file_size_bytes,source_kind)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            video_id, title, performer, filename, int(sort_order), visible_flag, ready,
            datetime.now(timezone.utc).isoformat(), ingest_status, ingest_reason,
            int(file_size_bytes), source_kind,
        ),
    )


def admin_videos(connection):
    return connection.execute(
        "SELECT * FROM videos ORDER BY sort_order, added_at, id"
    ).fetchall()


def video_by_id(connection, video_id):
    return connection.execute(
        "SELECT * FROM videos WHERE id=?", (video_id,)
    ).fetchone()


def visible_videos(connection):
    return connection.execute(
        "SELECT * FROM videos WHERE visible=1 AND fast_start=1 ORDER BY sort_order, added_at"
    ).fetchall()
