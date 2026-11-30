## Exploration: Admin video upload (`video-upload`)

### Current State

The site has **no upload surface**. A repository-wide search finds no `request.files`, `multipart/form-data`, `secure_filename` or `MAX_CONTENT_LENGTH` in `app/`, `templates/` or `tests/`. Videos enter the library manually: copy a file into `data/videos/`, then call `app.db.register_video()` from a Python shell. The `data/` directory does not exist in the checkout; it is created lazily by `init_db()` and by test fixtures.

The admin panel (`templates/admin_calendar.html`) manages events, reservations, promotions and comments only. There is no video list, no curation action and no storage usage display.

The archived change closed as **PASS WITH WARNINGS**; WARNING 2 (`verify-report.md:127`, archive report #181) is still open: design D4 promises a 2 GiB per-file / 40 GiB total ingest budget "enforced at registration" and a fast-start media probe, but `app/db.py:63-70` `register_video()` accepts a caller-supplied `fast_start` flag and derives `visible` from it. Nothing probes the file; the only `st_size` read is `app/media.py:77` for streaming. Canonical specs still pass because non-conforming rows are hidden from public reads.

### Exact Integration Points

| Concern | Current implementation | Upload implication |
|---|---|---|
| Admin URL prefix | `app/auth.py:10` `Blueprint("admin", url_prefix="/admin")`; `app/admin.py:8` `Blueprint("admin_calendar", url_prefix="/admin")` | New blueprint `admin_upload`, `url_prefix="/admin"`; register in `app/__init__.py:5,19-25`. |
| Login gate | `app/auth.py:58-61` `lan_only()` before_request (403 off-LAN); `app/admin.py:13-18` `gate()` before_request: skip unless `request.path.startswith("/admin/")`, then 403 off-LAN, redirect to `url_for("admin.login")` if no session | Blueprint guards are local, not global. A new blueprint MUST re-apply `gate()` (import it and use `bp.before_request(gate)`) or it will be reachable without login. |
| CSRF | `app/auth.py:48-56` `@csrf_required`: 401 if no `session["admin"]`, 400 if `check_csrf(request.form.get("csrf_token"), session["csrf_token"])` fails | Decorator reads `request.form`, so a hidden form field in a `multipart/form-data` POST still works. A header-only token would be ignored. Keep hidden `csrf_token` input in the upload form. |
| Session | `session["admin"]`, `session["csrf_token"]`; cookies HTTPONLY, SameSite=Lax, Secure=False (`app/__init__.py:16-18`) | No new auth mechanism; do not introduce multi-user or TLS. |
| DB registry | `app/db.py:6-10` `videos(id, title, performer, stored_filename, poster_filename, sort_order, visible, fast_start, added_at)`; `register_video()` at `:63-70`; `visible_videos()` at `:72-75` filters `visible=1 AND fast_start=1` | Add ingest state (status + reason + byte size) before a bad file can be reported to the admin. Any schema change needs the timestamped backup from `backup_db()` (`app/db.py:51-61`) per config rule. |
| Roots | `VIDEO_ROOT=data/videos`, `MEDIA_ROOT=data/media` (`app/config.py:5`, `config.yaml:4-5`). `MEDIA_ROOT` is used only by promotions (`app/promotions.py:82`); video and poster paths both resolve under `VIDEO_ROOT` (`app/public.py:12-20`, `app/media.py:25-31`) | Upload MUST write under `VIDEO_ROOT` with a single-component generated filename; create the directory with `mkdir(parents=True, exist_ok=True)`. Do not write into `MEDIA_ROOT`. |
| Playback | `app/media.py:72-97` `/v/<video_id>` returns 200/206/416, 64 KiB chunks, `video/mp4`, `nosniff`; `app/public.py:70-98` `/watch/<id>` and `/poster/<id>` | Uploaded files become streamable only after a row has `visible=1 AND fast_start=1`. Reuse the existing route; do not add a second streaming endpoint. |

### Security Constraints for Multipart Upload

1. **Gate the whole route**: `/admin/videos/upload` (POST) and any admin listing GET must sit behind the existing LAN + login gate and `@csrf_required`. Test 403 off-LAN, 302/401 anonymous, 400 without CSRF.
2. **Never trust the client filename for storage**: read `secure_filename(file.filename)` only for validation/display hints, then generate an opaque stored name (`uuid4().hex + ".mp4"`). It must be one path component with no separator, so `realpath` containment is trivially true. Reject empty/unsafe names.
3. **Validate type, not the declared MIME**: allow only an `.mp4` suffix plus an `ftyp` brand check from file bytes. Reject `.exe`, `.mkv`, `.mov`, double extensions and content that is not an MP4 container. Ignore the browser `Content-Type`.
4. **Bounded streaming to disk**: iterate `file.stream` in fixed 64 KiB chunks into a temporary file inside `VIDEO_ROOT`, count bytes as they arrive, abort and unlink the partial file as soon as the cap is exceeded. Never call `file.read()` with no size. Flask `MAX_CONTENT_LENGTH` may be set as an early coarse guard but is not the enforcement point (it works on the whole request, not the accumulated file).
5. **Size budget**: 2 GiB per file; 40 GiB cumulative across everything stored in `VIDEO_ROOT`, including hidden/rejected files so they cannot bypass the cap. Sum `st_size` of flat regular files in the root and serialize write+register with a process `threading.Lock` plus a `BEGIN IMMEDIATE` DB transaction; a single-process threaded Flask server makes this sufficient without file locks.
6. **Path and symlink containment**: resolve the destination parent and require it equals the resolved root; open with `O_CREAT | O_EXCL | O_NOFOLLOW`; atomic `os.replace()` from temp to final name only after validation. No subdirectories, no directory listing route.
7. **No path disclosure**: error responses show a reason code and neutral Spanish copy (e.g. "Archivo demasiado grande"), never the absolute path, the generated name or a stack trace. Admin list shows title, ID and status, not filesystem paths.
8. **No transcoding, no ffmpeg**: consistent with D1/D4 and the host constraint.

### Implementing the Accepted Ingest Guard in This Change

- **Fast-start probe without ffmpeg**: MP4 fast-start means the `moov` atom precedes `mdat`. Read only top-level box headers (8 bytes: 4-byte big-endian size + 4-byte type; when `size == 1`, read the following 8-byte 64-bit largesize). Walk `ftyp` → optional `free`/`skip` → `moov` / `mdat`; return fast-start only if `moov` is seen before `mdat`. Bound the scan (for example first 8 MiB or 64 boxes) and treat an undecidable/truncated/oversized header as non-conforming. Validate the `ftyp` brand (`isom`, `iso2`, `mp41`, `avc1`, ...) in the same pass. This is a container-layout check, not a codec decode; H.264/AAC sample-entry verification stays out of scope and should be documented as a limitation.
- **Bad files**: still store the file but register it with `fast_start=0`, `visible=0` and a new ingest reason (`oversize`, `budget_exceeded`, `not_mp4`, `no_fast_start`), then surface those rows in the admin list with neutral status labels. They remain hidden from `/` and `/v/<id>` by the existing filters. Keeping the file lets the admin inspect or delete it; deleting the temp file instead would lose evidence. This is a decision point (see questions).
- **Keep existing callers working**: `register_video()` is called directly by `tests/test_schema.py`, `tests/test_range.py`, `tests/test_public.py` and `tests/smoke_range.sh` with tiny synthetic payloads. Putting the new validation *inside* `register_video()` would break those tests. Recommended split: add a reusable `validate_video_file()` + `ingest_video()` in a new `app/upload.py`, have the HTTP route call those, and keep `register_video()` as the thin DB insert (optionally gaining an `ingest_status`/`reason` parameter with a backward-compatible default). Reconcile this explicitly with the archive follow-up wording during design.
- **Budget constants** live in `app/config.py` DEFAULTS and `config.yaml` so tests can override them with small values instead of allocating GiB.

### Affected Areas

- `app/upload.py` — NEW: sanitize, chunked write, size/budget guard, MP4 atom probe, atomic rename, DB registration.
- `app/__init__.py` — register the new blueprint.
- `app/config.py`, `config.yaml` — `MAX_UPLOAD_BYTES`, `VIDEO_LIBRARY_BUDGET_BYTES`, `UPLOAD_CHUNK_SIZE`, probe scan limits.
- `app/db.py` — schema columns for ingest status/reason/byte size, backup before schema change; optional new `uploaded_videos()` query.
- `app/admin.py` or a new `admin_upload.py` — upload + listing/publish/reject routes, reusing `gate()` and `@csrf_required`.
- `templates/admin_calendar.html` (or a new `admin_videos.html`) — upload form with `enctype="multipart/form-data"` and hidden `csrf_token`; admin status list; optional free-space display.
- `tests/test_upload.py` — NEW: security, guard and probe tests with Flask test client; `tests/smoke_range.sh` may gain one uploaded-file stream check.
- Canonical specs `openspec/specs/video-library/spec.md` and `openspec/specs/admin-access/spec.md` — delta additions in `sdd-spec`, not in this explore phase.

### Approaches

1. **New `admin_upload` blueprint + dedicated ingest module (recommended)** — Pros: isolates guard logic, keeps existing `register_video()` callers intact, reuses LAN/login/CSRF by importing `gate()`; rollback is additive. Cons: one more blueprint to remember to guard; small config/schema surface. Effort: Medium.
2. **Add upload routes to the existing `admin_calendar` blueprint** — Pros: guard already attached, fewer wiring changes. Cons: mixes video ingest into calendar admin, makes the 400-line budget harder, and couples unrelated rollback boundaries. Effort: Low-Medium.
3. **Standalone `/upload` endpoint with ad-hoc guard** — Pros: shortest path for a single form. Cons: duplicates LAN/login/CSRF logic, high risk of a missed gate, and diverges from the D2 trust boundary. Reject. Effort: Low but unsafe.

### Recommendation

Take approach 1. Keep the upload form on the authenticated, LAN-gated `/admin` surface, implement the ingest guard once in `app/upload.py`, and treat this change as the vehicle that closes the accepted D4 warning. Public behavior stays unchanged: only curated `visible=1 AND fast_start=1` rows are listed or streamed.

### First-Slice Boundary (400-line review budget)

- **Slice 1 (backend ingest core, ~350-400 authored lines)**: `app/upload.py`, config constants, schema columns + backup helper call, `tests/test_upload.py`. Deliverable: a guarded POST endpoint that writes safely, enforces both budgets, probes fast-start and records status; verified by unit/integration tests.
- **Slice 2 (admin UI + curation, ~250-300 authored lines)**: template, listing, publish/reject/delete actions, optional free-space display and their tests.
- Both slices target `main` as stacked PRs (cached `stacked-to-main`); the D4 guard lands in slice 1 so it cannot be deferred into a later change.

### Test Strategy

stdlib `unittest` + Flask test client, no ffmpeg and no browser tooling. Build a synthetic MP4 in `io.BytesIO` from `ftyp`/`moov`/`mdat` box headers and post it as `data={"file": (BytesIO(...), "clip.mp4"), "title": ..., "csrf_token": token}` with `content_type="multipart/form-data"`. Override budget constants via `create_app(overrides=...)` so oversize cases do not allocate GiB. Cover: valid fast-start accepted and hidden-or-published per decision; `mdat`-before-`moov` flagged and absent from `/` and `/v/<id>`; per-file and cumulative caps reject and leave no partial file; chunked reader never exceeds 64 KiB; traversal/double-extension/`.exe` filenames rejected and stored names have no separators; destination stays inside `VIDEO_ROOT` and symlinks are refused; 403 off-LAN, 302/401 anonymous, 400 missing CSRF; error bodies contain no filesystem path; no directory-listing route. Run `python3 -m unittest discover -s tests` (use the project `.venv` where Flask is installed).

### Open Product Questions (need user input before proposal)

1. **Manual path**: keep the copy-to-`data/videos/` + `register_video()` workflow as a break-glass/recovery method, or make the UI the only supported ingest path?
2. **Publishing**: should an accepted upload auto-publish (`visible=1`), or stay hidden pending admin curation of title/performer/order and a one-click publish?
3. **Bad files**: keep a rejected file on disk hidden with a reason for admin inspection, or delete it immediately and keep only the reason in the DB?
4. **Poster images**: allow an optional poster upload in this change, or keep the existing client-canvas/static-placeholder fallback?
5. **Delete/replace**: can the admin delete or replace an uploaded video from the UI, or is that still a filesystem/DB operation?
6. **Free space**: show remaining budget/free disk in the admin panel, or keep it internal to the guard?

Recommended defaults: keep the manual path but route it through the same validator; uploads stay hidden pending curation; rejected files are kept hidden with a reason; no poster upload, no delete/replace and no free-space UI in the first slice.

### Risks

- Missing `gate()` on the new blueprint would expose uploads outside the LAN/login boundary; test it explicitly.
- Putting validation inside `register_video()` breaks existing synthetic-payload tests; keep the thin-insert contract.
- A header-only fast-start probe is a layout check, not a codec check: a file can pass and still fail in some players. Document the limitation.
- Concurrent uploads can race the cumulative budget without the lock/`BEGIN IMMEDIATE` serialization.
- Schema additions require the timestamped DB backup before apply; uploads and hidden files consume real disk on the Pi/SSD.
- `MAX_CONTENT_LENGTH` set too low globally would also affect other POST forms; prefer per-route chunk counting.

### Ready for Proposal

**No — pending the six product questions.** Recommended defaults are listed above; once the user confirms or overrides them, `sdd-propose` can fix scope, rollback and the two-slice delivery boundary.
