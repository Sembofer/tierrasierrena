## Exploration: Public web site for the corridos band "tierrasierrena"

### Current State

Greenfield project. `/mnt/ssd/projects/tierrasierrena` contains only `openspec/` (config, empty `specs/`, empty `changes/archive/`) and `.atl/skill-registry.md`; there is no application code, no git repository, no stack, no conventions, no tests and no CI.

Verified host facts (checked directly, not assumed):

| Fact | Value | Consequence |
|------|-------|-------------|
| Architecture / host | `aarch64`, `raspberry-fer` | Native packages only; avoid heavy build toolchains on first slice |
| Python | 3.13.5 | `sqlite3`, `http.server`, `hashlib` (PBKDF2/scrypt), `unittest` available with zero installs |
| Node | 20.19.2, npm 9.2.0 | Viable alternative; native DB drivers may need aarch64 compilation |
| Docker | 29.7.2 | Available but adds ops/build cost; not needed for the first slice |
| PHP | Not installed | No PHP-based CMS or admin panel |
| ffmpeg | Not installed | **No server-side transcoding or frame extraction** |
| Test runner | None configured | Use stdlib `unittest` or `node:test` to avoid new tooling |

No existing behavior constrains the design. Every decision below is a proposal for the design phase, not a committed stack choice.

### Affected Areas

This is a greenfield build, so "affected areas" are the files/directories the first slice will create rather than existing code to modify:

- `openspec/config.yaml` — already records host limits, artifact language, and the absence of PHP/ffmpeg; no change needed for exploration.
- `openspec/specs/` — currently empty; domain specs (`videos`, `calendar`, `reservations`, `promotions`, `comments`, `admin`) will be created by later SDD phases.
- `openspec/changes/tierrasierrena/` — this exploration artifact; subsequent proposal/spec/design/tasks artifacts belong here.
- Application root (to be defined in design) — will hold the server package, templates/static assets, SQLite database, and a video directory outside the public web root.
- Local video library on the Pi disk — input only; must never be exposed as a raw browsable directory.

### Approaches

Comparison is deliberately at the "direction" level; the exact framework is a design-phase decision.

1. **Static-only site (pre-rendered HTML + client JS)** — serve a catalog page and raw video files with no application backend.
   - Pros: Near-zero runtime cost, trivial deployment, naturally good fit for the Pi.
   - Cons: Cannot satisfy reservations with moderation, admin-editable promotions, or comment approval — all three require persistent server-side state and an authenticated writer. Would need an external service, which conflicts with the local-Pi intent.
   - Effort: Low for the site, but **insufficient for full scope**; usable only as a frontend baseline.

2. **Lightweight Python, stdlib only (`ThreadingHTTPServer` + `sqlite3` + custom Range handler)** — one process, no pip installs.
   - Pros: Zero dependency risk on aarch64, smallest footprint, `sqlite3` and `hashlib` cover storage and password hashing, systemd service is simple.
   - Cons: Must hand-roll HTTP Range, routing, form validation, sessions/CSRF and templating — more correctness surface and more code to review.
   - Effort: Medium.

3. **Lightweight Python micro-framework (Starlette/FastAPI-class) + SQLite + built-in Range file response** — small ASGI app behind uvicorn.
   - Pros: Range-capable file responses and routing come from the framework, Pydantic-style validation reduces hand-written checks, easy to add admin auth, still one modest process (~tens of MB RAM), pip packages are pure-Python on aarch64.
   - Cons: Adds a pip/venv step and version pinning; async runtime is more machinery than a tiny stdlib server; care needed to keep the dependency set small.
   - Effort: Low–Medium.

4. **Node.js (Express + `better-sqlite3` or a JSON store)** — single Node process with `send`-based static serving.
   - Pros: `express.static`/`send` implements Range correctly out of the box, Node 20 is present, comfortable JSON API development.
   - Cons: Native SQLite driver may need aarch64 compilation (prebuilt binaries uncertain); npm tree and memory use are larger than Python; a JSON store would need manual write-safety for concurrent admin edits.
   - Effort: Medium.

5. **Containerized stack (nginx + app + DB via Docker)** — nginx terminates HTTP and serves videos with native Range support.
   - Pros: Very robust static/Range serving, clean separation, reproducible images.
   - Cons: Build and ops overhead on a small host, larger first slice, slower iteration; nginx alone does not solve the dynamic/admin requirements.
   - Effort: High — defer to a hardening phase, not the first slice.

### Recommendation (direction, not a final stack decision)

**Favor a lightweight Python service backed by SQLite, with videos served directly from disk through a Range-capable file response, and a minimal server-rendered or light-JS frontend.** Start from approach 3 (micro-framework) because correct Range handling, validation, and routing are the riskiest technical pieces and mature libraries remove that burden; keep approach 2 (stdlib only) as the fallback if dependency installation is blocked on the Pi. Static-only (1) is a useful frontend sketch but cannot deliver the whole product, and Docker/Node (4–5) are viable but less attractive on this host.

Rationale: `sqlite3` is already in the Python stdlib, browser video serving needs no transcoding if ingest is constrained to playable formats, and one small service is easy to run and back up on a single Raspberry Pi.

Let the design phase choose the exact framework, template strategy, auth library, and whether nginx is introduced later.

### Serving local video safely without ffmpeg

- **Format reality:** without transcoding, the server can only serve bytes; playback depends entirely on browser codec support. `MP4` container with `H.264` video + `AAC` audio is the safest cross-browser target. `WebM`/VP9/Opus works in most desktop browsers but is not a safe sole format for Safari/iOS. Define an accepted-format contract at ingest instead of trying to convert at request time.
- **Fast-start requirement:** an MP4 whose `moov` atom sits at the end cannot be played progressively and breaks seeking and client-side thumbnails. Require "web-optimized"/fast-start files; this can be checked with a tiny header scan for `moov` near the start — no ffmpeg needed. Files that fail should be flagged in the admin UI, not silently broken for clients.
- **HTTP Range is mandatory:** browsers send `Range: bytes=<start>-<end>` to seek. The server MUST answer `206 Partial Content` with `Accept-Ranges: bytes`, `Content-Range`, correct `Content-Length`, and `Content-Type: video/mp4`. Python's plain `SimpleHTTPRequestHandler` ignores Range and returns the whole file — do not use it unmodified.
- **Safe path handling:** never map a user-supplied filename to disk. Keep an explicit `videos` registry row per file, address files by opaque ID, resolve with `realpath`, and verify the result stays inside the configured video root (defeats `../` traversal and symlink escapes). Disable directory listing, set `X-Content-Type-Options: nosniff`, and keep the video directory outside any static asset route.
- **Thumbnail strategy (no ffmpeg):** (1) accept a sidecar poster image (`.jpg`/`.webp`) supplied with each video and store its name in the registry — simplest and deterministic; (2) if no poster exists, generate one in the browser by loading the video with `preload="metadata"`, seeking to ~1 s, drawing to `<canvas>` and using `toDataURL()` — same-origin only, requires a browser-playable, fast-start file; (3) fall back to a static placeholder. Never attempt server-side frame extraction on this host.
- **Capacity:** videos are large relative to a Pi disk. Decide a storage budget and a maximum file size, and keep the library on the SSD mount if possible; serving is byte streaming, so memory must stay bounded (stream file chunks, never load a whole video into memory).

### Data Model Sketch

Conceptual tables (names and exact types belong to design):

- **`videos`** — `id`, `title`, `performer`, `stored_filename` (safe, registry-controlled), `poster_filename` (nullable), `sort_order`, `visible`, `added_at`. Enables ID-based addressing and admin curation.
- **`events`** — `id`, `title`, `description`, `starts_at` (timezone-aware), `ends_at` (nullable), `location`, `status` (`draft` / `published` / `cancelled`), `created_at`, `updated_at`.
- **`reservations`** — `id`, `event_id` (nullable — a booking may be a standalone date), `requested_start`/`requested_end`, `client_name`, `email`, `phone` (nullable), `message` (nullable), `status` (`pending` / `confirmed` / `rejected` / `cancelled`), `created_at`, `decided_at`, `decided_by` (admin id).
- **`date_locks`** (only if booking blocks a date) — `date`, `reservation_id` (nullable for admin-added holds), unique constraint per date. Avoids double booking without relying on application-level checks.
- **`promotions`** — `id`, `title`, `body`, `image_path` (nullable), `valid_from` (nullable), `valid_until` (nullable), `active`, `sort_order`, `created_at`, `updated_at`, `updated_by`.
- **`comments`** — `id`, `author_name`, `body`, `moderation_status` (`pending` / `approved` / `rejected`), `created_at`, `moderated_at`, `moderated_by`. Public queries filter to `approved` only; render as escaped text, never raw HTML.
- **`admin_users`** — `id`, `username`, `password_hash` (PBKDF2/scrypt from `hashlib`), `role`, `created_at`, `last_login_at`. Sessions via signed cookies or a server-side session table; CSRF tokens on every state-changing form.
- **Cross-cutting:** store all timestamps in UTC and render in the band's local timezone; keep uploads and the database on a path included in the backup plan.

### Open Product Questions (answer in the propose phase)

These materially change scope and MUST be resolved before finalizing the proposal:

1. **Reservation confirmation semantics** — does a client submission become confirmed immediately, or stay `pending` until an admin approves it? Is an email confirmation required (no mail server is configured on this host today)?
2. **Does a booking block a date?** — should a confirmed reservation prevent a second booking or hide that date from the calendar? Soft request vs hard availability constraint changes the data model (`date_locks`).
3. **Admin access model** — one shared admin password or multiple named accounts? Who can change it? Should admin routes be LAN-only, or reachable from the internet?
4. **Video ingestion path** — who copies videos to the Pi, into which directory, and in what format? Are existing files already browser-playable MP4/H.264 with fast-start? Is an admin upload endpoint required, or is direct disk copy acceptable? What is the disk budget / max file size?
5. **Public site language** — Spanish (likely for a Mexican corridos band's audience), English, or bilingual? This determines all UI copy; SDD artifacts stay in English by default.
6. **Comments scope and abuse controls** — general guestbook or tied to videos/events? Anonymous posting allowed? Is basic rate limiting / moderation-queue visibility enough for the first slice, or is captcha/moderation detail required?
7. **Calendar source and promotion media** — are events authored by an admin inside the app (assumed) or imported from an external calendar? Do promotions need images and expiry dates, or is text-only sufficient for v1?

### Risks

- **No transcoding (hard boundary):** any non-browser-playable or non-fast-start video will fail or seek poorly; the product must define and enforce an accepted-format contract and show a clear admin warning.
- **Range correctness:** a handler that ignores `Range` breaks seeking and Safari playback; must be verified with explicit HTTP checks.
- **Path traversal / accidental exposure:** mapping user input to filenames or exposing the video directory as static files could leak arbitrary Pi files; ID-based registry plus `realpath` containment is required.
- **No mail server / no TLS configured:** email confirmations and secure public admin login are not available by default; first slice should rely on on-page status and LAN-only admin binding, with HTTPS as a later hardening item.
- **Single disk, no backup strategy:** database and media live on one Pi disk; disk capacity and backups need an explicit decision before storing user content.
- **No configured test runner:** verification must use stdlib `unittest` / `node:test` plus scripted HTTP smoke checks (`curl` Range assertions), not an assumed CI pipeline.
- **Scope vs review budget:** full feature set is a large first slice against the 400-line review budget; with `delivery_strategy: ask-on-risk`, expect a decision before apply and plan chained slices (e.g., video/calendar read-only core, then reservations+admin, then promotions+comments moderation).

### Ready for Proposal

**Yes, with conditions.** The direction above is investigable and the design phase can proceed, but the orchestrator should ask the user the seven open product questions first — especially reservation confirmation/blocking, video ingest format, admin access, and site language — because each changes data model or UI scope. Do not lock a framework or commit to email confirmations, HTTPS, or transcoding until those answers arrive.
