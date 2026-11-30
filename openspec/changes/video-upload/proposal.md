# Proposal: Admin video upload

## Intent

Admins cannot upload videos through the site; they must copy files into `data/videos/` and call `register_video()` manually. The archived `tierrasierrena` change closed PASS WITH WARNINGS with D4 still open: `register_video()` trusts caller-supplied `fast_start`, no file/budget probe exists, and no ingest guard protects a future multipart route. This change adds a guarded admin upload flow while closing D4.

## Scope

### In Scope
- Admin-only `multipart/form-data` upload under `/admin`, behind LAN+login gate and hidden CSRF token.
- Safe chunked write under `VIDEO_ROOT` (opaque generated filename, `O_CREAT|O_EXCL|O_NOFOLLOW`, atomic rename, 64 KiB chunks).
- Validation: `.mp4` suffix, `ftyp` brand check, bounded `moov`-before-`mdat` probe (no ffmpeg), 2 GiB per-file cap, 40 GiB cumulative budget including hidden/rejected files.
- Ingest status/reason columns and timestamped DB backup before schema change.
- Hidden-until-publish curation (`visible=1` only after explicit admin publish).
- Rejected files kept on disk hidden with admin-visible reason; never streamable; count toward budget.
- Delete and replace actions for uploaded videos.
- Admin storage indicator (used/available budget).
- Manual `register_video()` kept as break-glass/recovery, routed through the same validator helper.

### Out of Scope
- ffmpeg/transcoding, codec-level H.264/AAC decode validation (documented limitation).
- TLS/multi-user admin, public upload, external storage, scheduled expiry.
- Poster upload (canvas/static placeholder remains).
- New streaming endpoint (reuse `/v/<id>`).
- Canonical spec changes in propose phase.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `video-library`: add guarded ingest contract, ingest status/reason visibility rules, and curation/publish/delete/replace behavior while preserving public `visible=1 AND fast_start=1` reads.
- `admin-access`: extend admin state-changing surface with upload/curation/delete/replace actions, all LAN+login+CSRF protected.

## Approach

Add `app/upload.py` with reusable `validate_video_file()` and `ingest_video()` helpers. The HTTP route, admin UI, and manual recovery path all call the same validator. Keep `register_video()` as thin DB insert for backward compatibility with existing synthetic-payload tests; it gains optional ingest metadata defaults but does not perform filesystem/media validation. This reconciles the archive warning ("enforced at registration") by enforcing at ingest through the shared helper while preserving the legacy insert contract.

Serialize budget checks with a process `threading.Lock` and `BEGIN IMMEDIATE`. Probe only top-level MP4 boxes within bounded scan limits; treat undecidable/truncated layout as non-conforming. Store rejected files with `visible=0, fast_start=0` and reason; show neutral Spanish status in admin.

## Affected Areas

| Area | Impact | Description |
|------|--------|-------------|
| `app/upload.py` | New | Chunked write, validation, probe, budget, ingest helper |
| `app/db.py` | Modified | Ingest status/reason/size columns, backup before schema change, queries |
| `app/config.py`, `config.yaml` | Modified | Upload/budget/probe constants |
| `app/admin.py` or `app/admin_upload.py` | New/Modified | Upload, publish, delete, replace routes; reuse `gate()` + `@csrf_required` |
| `app/__init__.py` | Modified | Register upload blueprint |
| `templates/admin_*.html` | Modified/New | Multipart form, hidden CSRF, status list, storage indicator |
| `tests/test_upload.py` | New | Security, guard, probe, budget, curation tests |
| `openspec/specs/video-library/spec.md` | Modified later | Delta spec in sdd-spec phase |
| `openspec/specs/admin-access/spec.md` | Modified later | Delta spec in sdd-spec phase |

## Risks

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| Missing gate/CSRF on upload blueprint exposes admin surface | Low | Import/reuse `gate()`, `@csrf_required`; explicit 403/302/400 tests |
| Validation inside `register_video()` breaks 44 existing tests | Med | Keep thin insert; shared validator in `app/upload.py` |
| Header-only probe misses codec issues | Med | Document limitation; non-fast-start/invalid container still rejected/hidden |
| Concurrent uploads race budget | Med | `threading.Lock` + `BEGIN IMMEDIATE` + size accounting |
| Global `MAX_CONTENT_LENGTH` affects other POST forms | Low | Prefer per-route chunk counting; coarse cap only if scoped safely |
| Review budget over 400 lines | High | Two stacked slices; `sdd-tasks` forecasts line counts; `ask-on-risk` gate before apply |

## Rollback Plan

Before any schema change, run `backup_db()` to create a timestamped copy under `data/backups/`. New upload columns are additive; rollback restores DB backup, reverts code, restarts service, and removes only files created by this change (identified by upload ingest rows/opaque names) without touching pre-existing catalog files or rows. Hidden/rejected files are ordinary files under `VIDEO_ROOT` and can be deleted during rollback.

## Dependencies

- Existing Flask app, SQLite WAL DB, `VIDEO_ROOT`, LAN/admin session/CSRF helpers.
- No ffmpeg, no new Python packages required.

## Delivery Shape

Two stacked slices targeting `main` under cached `stacked-to-main`, `ask-on-risk`, 400-line budget:

1. **Slice 1 — backend ingest core + guard + tests**: `app/upload.py`, config/constants, schema/backup, ingest route/helper, validation/probe/budget/CSRF/LAN tests. Closes D4.
2. **Slice 2 — admin UI + curation + tests**: admin list/form, publish/delete/replace, storage indicator, status labels, template/route tests.

`sdd-tasks` MUST forecast authored line counts and emit the exact guard lines. If forecast exceeds budget/risk, apply waits for explicit user decision per `ask-on-risk`.

## Success Criteria

- [ ] Only `visible=1 AND fast_start=1` rows appear in public catalog and `/v/<id>`.
- [ ] Off-LAN, anonymous, and missing/invalid CSRF upload attempts are rejected (403/redirect/400).
- [ ] Upload writes are chunked; no partial/temp files remain after rejection/failure.
- [ ] Rejected files are stored hidden with reason, never streamable, and included in 40 GiB budget.
- [ ] Per-file 2 GiB and cumulative 40 GiB caps cannot be bypassed by hidden/rejected files.
- [ ] Manual `register_video()` path remains usable and routes through shared validator helper.
- [ ] Delete/replace works in admin and preserves containment/no-path-disclosure rules.
- [ ] Admin panel shows used and available storage budget.
- [ ] Existing 44 tests keep behavior; new upload tests pass under `python3 -m unittest discover -s tests`.
