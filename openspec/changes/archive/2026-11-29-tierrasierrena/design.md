# Design: tierrasierrena public site

## Technical Approach

Single-process Flask + `sqlite3` site on Raspberry Pi (aarch64, Python 3.13.5), server-rendered with Jinja2. Videos stream from an ID registry outside static routes. Covers all six proposal capabilities; no PHP, ffmpeg, transcoding, TLS, or Docker.

## Architecture Decisions

### D1: Runtime

| Option | Tradeoff | Decision |
|---|---|---|
| stdlib `ThreadingHTTPServer` | Zero deps; hand-rolled Range/CSRF | Fallback if pip blocked |
| Flask 3.x pinned + `sqlite3` | ~7 pure-Python wheels; built-in Range, sessions, auto-escape | **CHOSEN** — lowest-risk small footprint on aarch64; `requirements.txt` pins versions |
| Node / nginx+Docker | Native build or ops overhead | Rejected |

### D2: Binding, auth, TLS

| Option | Tradeoff | Decision |
|---|---|---|
| Public bind + TLS | Certs; out of scope | Rejected |
| LAN bind + one password + CSRF | LAN trust boundary | **CHOSEN** — bind LAN interface, reject non-`is_private` peers (403); PBKDF2 hash in `admin_credentials`; server-side session cookie + per-session token via `compare_digest` on every POST; no TLS, no multi-user |

### D3: Storage

| Option | Tradeoff | Decision |
|---|---|---|
| JSON file | Concurrent writes unsafe | Rejected |
| SQLite WAL + constraints | Transactional | **CHOSEN** — UTC timestamps, FKs; `date_locks.date PK` prevents double booking; status CHECKs encode spec states |

### D4: Video serving

| Option | Tradeoff | Decision |
|---|---|---|
| Static dir | Traversal/listing | Rejected |
| ID registry + `realpath` + Range | Ingest checks needed | **CHOSEN** — opaque ID→`stored_filename`; `realpath` must stay under `VIDEO_ROOT`; `206` with `Accept-Ranges`, `Content-Range`, `Content-Length`, `video/mp4`, `nosniff`; 64 KiB chunks; `416` bad range; `200` no Range |

No transcoding: fast-start MP4/H.264/AAC accepted, bad files flagged and hidden. Poster sidecar → client canvas → static placeholder. **40 GiB budget, 2 GiB max file** in `data/videos/` (SSD), enforced at registration; memory bounded.

### D5: Frontend

| Option | Tradeoff | Decision |
|---|---|---|
| SPA | JS build tooling | Rejected |
| Jinja2 + minimal vanilla JS | Simple deploy | **CHOSEN** — auto-escaped server-rendered pages; JS only for `wa.me` prefill and canvas poster; public copy in Mexican Spanish |

### D6: Deploy/backup

**CHOSEN** systemd unit + venv from pinned `requirements.txt`; helper copies `data/tierrasierrena.db` to `data/backups/tierrasierrena-YYYYmmdd-HHMMSS.db` before any schema change.

### D7: Tests

**CHOSEN** stdlib `python3 -m unittest discover -s tests`; `tests/smoke_range.sh` uses `curl -i -H 'Range: bytes=100-199'`. `strict_tdd` stays **false** — runner is tooling, not RED-first policy.

### D8: Slices

| Slice | Files | Guard |
|---|---|---|
| S1 | `app/{__init__,config,db,auth,media,public}.py`, `templates/{base,catalog,calendar}.html`, `static/`, `requirements.txt`, `deploy/*.service`, `tests/test_{schema,range,auth}.py`, `config.yaml` | Split S1a (schema/auth/Range) + S1b (public) if >400 lines |
| S2 | `app/{admin,reservations}.py`, `templates/{admin_calendar,booking}.html`, `tests/test_{calendar,reservations}.py` | <400 |
| S3 | `app/{promotions,comments}.py`, `templates/{promotions,guestbook}.html`, `tests/test_{promotions,comments}.py` | <400 |

## Data Flow

    Browser ──GET / ──────→ Flask ──→ SQLite (visible/published/approved only)
    Browser ──/v/<id> Range→ Flask ──realpath──→ data/videos (64 KiB, 206)
    Admin(LAN) ─login+CSRF→ Flask ──→ admin_sessions ──→ CRUD
    Client ──wa.me prefill→ WhatsApp; pending row kept for admin

## Interfaces / Contracts

```sql
videos(id TEXT PK, title, performer, stored_filename, poster_filename NULL,
       sort_order INT, visible INT, fast_start INT, added_at TEXT)
events(id TEXT PK, title, description, starts_at TEXT, ends_at TEXT NULL,
       location, status CHECK IN('draft','published','cancelled'), created_at, updated_at)
reservations(id TEXT PK, event_id NULL REF events, requested_start TEXT,
       requested_end TEXT, client_name, email, phone NULL, message NULL,
       status CHECK IN('pending','confirmed','rejected','cancelled'),
       created_at, decided_at NULL, decided_by NULL)
date_locks(date TEXT PK, reservation_id NULL REF reservations)
promotions(id TEXT PK, title, body, image_path NULL, valid_from TEXT NULL,
       valid_until TEXT NULL, active INT, sort_order INT, created_at, updated_at, updated_by NULL)
comments(id TEXT PK, author_name, body, moderation_status
       CHECK IN('pending','approved','rejected'), created_at, moderated_at NULL, moderated_by NULL)
admin_credentials(id INT PK CHECK(id=1), password_hash TEXT, updated_at TEXT)
admin_sessions(id TEXT PK, csrf_token TEXT, created_at TEXT, expires_at TEXT)
```

Approve = `INSERT date_locks` + `confirmed` in one transaction; cancel = `DELETE date_locks` + `cancelled`. Public reads filter `visible`, `published`, validity window, `approved`.

## Testing Strategy

| Layer | What | Approach |
|---|---|---|
| Unit | Range, containment, PBKDF2/CSRF, expiry | `python3 -m unittest` |
| Integration | Backup/restore, approve→lock, moderation | unittest + temp DB |
| E2E | `206` headers, `416`, traversal, CSRF reject | `curl` assertions |

## Threat Matrix

N/A — no shell/subprocess/VCS/PR/executable-classification/process boundary. HTTP routing safety is in D2/D4 with S1 RED tests.

## Migration / Rollout

No migration (greenfield). Timestamped DB copy before schema changes; restore = stop unit, copy back, restart. Init git at S1.

## Open Questions

- [ ] Set LAN bind IP and WhatsApp number at deploy.
- [ ] Confirm S1 split after sdd-tasks 400-line forecast.
