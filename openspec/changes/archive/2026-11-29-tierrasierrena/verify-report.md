```yaml
schema: gentle-ai.verify-result/v1
evidence_revision: sha256:282b438b9a486e4d0b0a1223d047193b4dea11916f64bc2d53b0d6e65af4916f
verdict: pass
blockers: 0
critical_findings: 0
requirements: 11/11
scenarios: 25/25
test_command: .venv/bin/python -m unittest discover -s tests && bash tests/smoke_range.sh
test_exit_code: 0
test_output_hash: sha256:282b438b9a486e4d0b0a1223d047193b4dea11916f64bc2d53b0d6e65af4916f
build_command: .venv/bin/python -m compileall -q app
build_exit_code: 0
build_output_hash: sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

## Verification Report

**Change**: tierrasierrena
**Version**: SDD change `tierrasierrena` (six new capabilities; no prior spec version)
**Mode**: Standard (strict_tdd: false per Engram `sdd-init/tierrasierrena` #159; strict-tdd module not loaded)
**Artifact store**: hybrid (filesystem + Engram)

### Completeness

| Metric | Value |
|--------|-------|
| Tasks total | 21 |
| Tasks complete | 21 |
| Tasks incomplete | 0 |

Task 5.1 is the verification work unit itself; it is checked `[x]` only after this report's passing verdict. Implementation tasks 1.1-4.4 were already complete (filesystem `tasks.md`, Engram `sdd/tierrasierrena/apply-progress` #175).

### Build & Tests Execution

**Build**: Passed — no compiled build or type-check step is configured for this Python project; `compileall` is used as the syntax/static build check.
```text
$ .venv/bin/python -m compileall -q app
exit=0; output empty (0 bytes); sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

**Tests**: 44 passed / 0 failed / 0 skipped; smoke harness PASS.
```text
$ .venv/bin/python -m unittest discover -s tests && bash tests/smoke_range.sh
............................................
----------------------------------------------------------------------
Ran 44 tests in 2.503s

OK
PASS: 206 exact bytes/headers, 416, 200, and opaque-ID denial (smoke_range.sh)
exit=0; 222 bytes; sha256:282b438b9a486e4d0b0a1223d047193b4dea11916f64bc2d53b0d6e65af4916f
```

**Coverage**: Not available — no coverage tool is configured in `requirements.txt` or `design.md` D7. Runtime scenario coverage is established by the matrix below instead.

### Spec Compliance Matrix

Counts are taken from the six retrieved specs: 11 requirements, 25 scenarios. Every scenario has a covering test that passed in the 44-test run or in `smoke_range.sh`.

| Requirement | Scenario | Test | Result |
|-------------|----------|------|--------|
| video-library / Curated catalog and ingest contract | Empty catalog | `tests/test_public.py > test_empty_catalog_shows_spanish_empty_state` | COMPLIANT |
| video-library / Curated catalog and ingest contract | Conforming entry | `tests/test_public.py > test_visible_fast_start_video_shown_with_player_link` | COMPLIANT |
| video-library / Curated catalog and ingest contract | Non-conforming file | `tests/test_schema.py > test_non_fast_start_video_is_hidden`; `tests/test_public.py > test_non_fast_start_and_missing_file_are_hidden` | COMPLIANT |
| video-library / ID-addressed Range streaming | Seek request | `tests/test_range.py > test_partial_range_returns_exact_bytes_and_headers`; `tests/smoke_range.sh` (curl 206 headers + exact bytes) | COMPLIANT |
| video-library / ID-addressed Range streaming | Containment escape | `tests/test_range.py > test_traversal_id_is_denied_without_path_disclosure`, `test_registered_escaping_filename_is_denied`; `tests/smoke_range.sh` | COMPLIANT |
| event-calendar / Admin-authored events | Publish an event | `tests/test_calendar.py > test_create_publish_and_public_visibility` | COMPLIANT |
| event-calendar / Admin-authored events | Unpublished event | `tests/test_public.py > test_draft_event_hidden_published_event_shown` | COMPLIANT |
| event-calendar / Public presentation language | Public rendering | `tests/test_public.py > test_spanish_labels_on_all_public_pages`; `tests/test_promotions.py > test_public_image_and_spanish_autoescaped_copy`; `tests/test_comments.py > test_spanish_copy_and_autoescaped_text` | COMPLIANT |
| reservations / WhatsApp prefill without email | Prefilled request | `tests/test_reservations.py > test_booking_creates_pending_and_prefills_whatsapp_without_email` | COMPLIANT |
| reservations / WhatsApp prefill without email | No email | `tests/test_reservations.py > test_booking_creates_pending_and_prefills_whatsapp_without_email` (also asserts no `smtplib`/`sendmail` in `app/reservations.py`) | COMPLIANT |
| reservations / Approval blocks the date | Approval | `tests/test_reservations.py > test_approve_blocks_date_and_second_booking_barred` | COMPLIANT |
| reservations / Approval blocks the date | Double booking | `tests/test_reservations.py > test_approve_blocks_date_and_second_booking_barred` (approve r2 false, 1 lock, booking POST 409) | COMPLIANT |
| reservations / Approval blocks the date | Cancellation | `tests/test_reservations.py > test_cancel_unblocks_date_and_allows_new_booking` | COMPLIANT |
| promotions / Admin promotion CRUD | Create with media | `tests/test_promotions.py > test_create_update_delete_and_public_sort_order` | COMPLIANT |
| promotions / Admin promotion CRUD | Update and delete | `tests/test_promotions.py > test_create_update_delete_and_public_sort_order` | COMPLIANT |
| promotions / Automatic expiry | Expired promotion | `tests/test_promotions.py > test_expired_future_and_inactive_hidden_without_deletion` (row retained) | COMPLIANT |
| promotions / Automatic expiry | Active promotion | `tests/test_promotions.py > test_expired_future_and_inactive_hidden_without_deletion`, `test_public_image_and_spanish_autoescaped_copy` | COMPLIANT |
| comments / Guestbook submission and moderation gate | Pending submission | `tests/test_comments.py > test_submission_pending_then_approved_is_public` | COMPLIANT |
| comments / Guestbook submission and moderation gate | Approval | `tests/test_comments.py > test_submission_pending_then_approved_is_public` | COMPLIANT |
| comments / Guestbook submission and moderation gate | Rejection | `tests/test_comments.py > test_rejected_comment_stays_hidden` | COMPLIANT |
| admin-access / Single shared password on LAN only | Correct password | `tests/test_auth.py > test_correct_password_grants_session` | COMPLIANT |
| admin-access / Single shared password on LAN only | Wrong password | `tests/test_auth.py > test_wrong_password_denied` | COMPLIANT |
| admin-access / Single shared password on LAN only | Off-LAN request | `tests/test_auth.py > test_off_lan_request_rejected` | COMPLIANT |
| admin-access / CSRF on state changes | Valid token | `tests/test_auth.py > test_valid_csrf_token_accepted` | COMPLIANT |
| admin-access / CSRF on state changes | Missing or invalid token | `tests/test_auth.py > test_post_without_csrf_rejected`; `tests/test_calendar.py > test_admin_post_requires_login_and_csrf_and_routes_survive` | COMPLIANT |

**Compliance summary**: 25/25 scenarios compliant (11/11 requirements covered); 0 UNTESTED, 0 FAILING, 0 PARTIAL.

### Correctness (Static Evidence)

| Requirement | Status | Notes |
|-------------|--------|-------|
| ID Range streaming without path disclosure | Implemented | `app/media.py:13-31` opaque-ID registry plus `realpath` containment; `app/media.py:83-97` 206/416/200 with `Accept-Ranges`, `Content-Range`, `Content-Length`, `video/mp4`, `nosniff`; 64 KiB chunks at `app/media.py:9,60-69`. Denied IDs return 404 with no path or registry detail. |
| Published/visible reads only | Implemented | `app/public.py:23-53` filters `visible=1 AND fast_start=1` and `status='published'`; missing/unsafe files dropped by `_safe_file()`. |
| WhatsApp prefill, no email | Implemented | `app/reservations.py:16-19,66-79` builds URL-encoded `https://wa.me/<number>?text=...`; no `smtplib`/`sendmail` import anywhere. Client `email` is a stored booking field, not an outbound channel. |
| Approve -> BLOCK, unblock | Implemented | `app/reservations.py:36-53` uses `BEGIN IMMEDIATE`, `date_locks.date` PK, and atomic insert + `confirmed`; cancel deletes the lock. Tests prove second approval and second booking are barred. |
| Promotions auto-hide | Implemented | `app/promotions.py:15-22` filters `active=1` plus ISO validity window; expired rows are hidden, not deleted (test asserts all rows remain). |
| Guestbook moderation | Implemented | `app/comments.py:14-23` public reads use `moderation_status='approved'`; admin approve/reject restricted to pending rows. |
| Mexican Spanish public copy | Implemented | `lang="es-MX"` in `templates/base.html:2`; Spanish labels asserted on catalog, calendar, promotions and guestbook; Jinja auto-escape verified with `<script>` payloads. |
| One-password LAN admin with CSRF | Implemented | `app/auth.py:12-16,18-37,58-80` PBKDF2-SHA256, `compare_digest`, `is_private` 403 guard; every POST route has `@csrf_required` or an explicit `check_csrf()` call (verified across `admin.py`, `reservations.py`, `promotions.py`, `comments.py`, `auth.py`). |
| No TLS / transcoding / email / path disclosure | Implemented | Plain HTTP on a LAN bind in `config.yaml:2-3` and `deploy/tierrasierrena.service:10`; no SSL/TLS, ffmpeg, transcode or mail dependency in `requirements.txt` or app code; containment assertions in `test_range.py`, `test_promotions.py:92` and `smoke_range.sh:103-109`. `https://wa.me` is an outbound client link, not server TLS. |

### Coherence (Design)

| Decision | Followed? | Notes |
|----------|-----------|-------|
| D1 Flask 3.x pinned + sqlite3 | Yes | `requirements.txt` pins Flask 3.1.3, Werkzeug 3.1.9, Jinja2 3.1.6; no PHP/Docker/Node. |
| D2 LAN bind + one password + CSRF, no TLS | Yes | `config.yaml:2`, `app/auth.py` guard, session cookie flags in `app/__init__.py:17-18`; no TLS surface. |
| D3 SQLite WAL + constraints | Yes | `app/db.py:5-49` WAL, FKs, CHECKs, `date_locks.date` PK, UTC timestamps; timestamped backup at `app/db.py:51-61`. |
| D4 ID registry + realpath + Range | Partial | Containment, 206/416/200, 64 KiB chunks, `nosniff`, no transcode and poster fallback chain are implemented. The stated 2 GiB per-file / 40 GiB total budget "enforced at registration" is not implemented, and `fast_start` is a caller-supplied flag with no media probe. See WARNING 2. |
| D5 Jinja2 + minimal vanilla JS | Yes | Auto-escaped templates, `es-MX`, `static/js/public.js` wa.me prefill and canvas poster with placeholder fallback; no build tooling. |
| D6 systemd + venv + backup | Yes | `deploy/tierrasierrena.service`, pinned `requirements.txt`, `backup_db()` tested for timestamped name and restore. |
| D7 unittest + smoke Range via curl | Yes | Exact declared command passes; smoke uses `curl -i -H 'Range: bytes=100-199'` with case-insensitive header match. |
| D8 Stacked slices S1a/S1b/S2/S3 | Yes | Commits `07dc9d2`, `7d38324`, `29a98ae`, `ccc55e2`, `dd1e391` recorded in Engram #175. |

### Admission / Persistence Note

`gentle-ai sdd-verify-validate` is unavailable in gentle-ai 4.3.1: the exact invocation returns `unknown command`, and `gentle-ai help` lists no `sdd-*` commands at all. The skill's validator gate therefore cannot run. Session preflight explicitly states that native SDD tooling is absent and the user approved artifact-based tracking, so the exact candidate bytes of this report are persisted to both `openspec/changes/tierrasierrena/verify-report.md` and Engram topic `sdd/tierrasierrena/verify-report` with this deviation recorded. No native attestation is implied.

### Issues Found

**CRITICAL**: None.

**WARNING**:
1. Native verify admission unavailable — `gentle-ai sdd-verify-validate --input ... --requirements 11 --scenarios 25` returns `Error: unknown command "sdd-verify-validate"`; `gentle-ai help` (4.3.1) has no `sdd-*` commands. Process/tooling gap, not an implementation defect; artifact-based persistence used as pre-approved.
2. Design D4 ingest guard incomplete — no 2 GiB per-file or 40 GiB total enforcement and no fast-start media probe: `app/db.py:63-70` `register_video()` accepts `fast_start` from its caller and derives `visible` from it; the only `st_size` use is `app/media.py:77` for streaming. Spec scenarios still pass because non-conforming rows are hidden.

**SUGGESTION**:
1. Deploy-time values are placeholders — `config.yaml:2` `BIND_HOST: 192.168.1.50` and `config.yaml:6` `WHATSAPP_NUMBER: 5210000000000`; design.md open questions remain unchecked. Set the real LAN IP and WhatsApp number at deploy.
2. The "No email" scenario is evidenced statically (`tests/test_reservations.py:58-60` asserts no `smtplib`/`sendmail` in source) rather than by a mail-capture harness. Add an explicit no-send assertion if a mail layer is ever introduced.

### Verdict

PASS WITH WARNINGS
All 11 requirements and 25 scenarios have passing runtime covering tests and the implementation matches the design except for the non-spec D4 ingest budget guard; no CRITICAL findings block archive review.
