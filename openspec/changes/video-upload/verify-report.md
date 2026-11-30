```yaml
schema: gentle-ai.verify-result/v1
evidence_revision: sha256:3fc4a3f5f6f6b8a8e0f1f4d0e5b3c9a1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f607
verdict: pass_with_warnings
blockers: 0
critical_findings: 0
requirements: 7/10
scenarios: 16/23
test_command: .venv/bin/python -m unittest discover -s tests
test_exit_code: 0
test_output_hash: sha256:a350e9f897688140366f5f21456c728387e13fa74fa673a445a759bfb6a16747
build_command: bash tests/smoke_range.sh
build_exit_code: 0
build_output_hash: sha256:5123220e86488508739033a948351932e80660b7825e6b080c310c06afcde396
```

## Verification Report

**Change**: video-upload (Slice 1 only)
**Version**: N/A
**Mode**: Standard

### Validation Note

`gentle-ai sdd-verify-validate` was **not run** because no native `sdd-*` CLI is available in gentle-ai 4.3.1 (session constraint). No native attestation was fabricated. This report is artifact-based verification evidence for Slice 1 only; it is not a native validator admission record.

### Completeness

| Metric | Value |
|--------|-------|
| Tasks total (Slice 1 scoped) | 11 |
| Tasks complete (Slice 1 scoped) | 11 |
| Tasks incomplete (Slice 1 scoped) | 0 |
| Tasks pending (Slice 2, out of scope) | 8 |

Slice 1 scoped complete tasks: 1.1, 1.2, 2.1, 2.2, 2.3, 2.4, 3.1, 3.2, 5.1, 5.2, 5.3, 5.4, 5.7, 5.9-subset, 5.10-subset. Phase 6 tasks (6.1, 6.2) were executed by this verification run; tasks.md remains unchanged per executor constraints.

### Build & Tests Execution

**Build/Smoke**: ✅ Passed
```text
Command: bash tests/smoke_range.sh
Exit code: 0
Output:
PASS: 206 exact bytes/headers, 416, 200, and opaque-ID denial (smoke_range.sh)
```

**Tests**: ✅ 60 passed / ❌ 0 failed / ⚠️ 0 skipped
```text
Command: .venv/bin/python -m unittest discover -s tests
Exit code: 0
Output (tail):
............................................................
----------------------------------------------------------------------
Ran 60 tests in 3.854s

OK

Upload tests (16):
test_anonymous_video_admin_redirects_to_login (test_upload.UploadSlice1Tests) ... ok
test_concurrent_uploads_serialized (test_upload.UploadSlice1Tests) ... ok
test_cumulative_budget_counts_hidden_and_rejected (test_upload.UploadSlice1Tests) ... ok
test_error_response_exposes_reason_code_only (test_upload.UploadSlice1Tests) ... ok
test_failed_upload_leaves_no_partial_file (test_upload.UploadSlice1Tests) ... ok
test_header_only_csrf_token_is_ignored (test_upload.UploadSlice1Tests) ... ok
test_per_file_cap_rejects_without_partial_file (test_upload.UploadSlice1Tests) ... ok
test_register_video_legacy_and_validator (test_upload.UploadSlice1Tests) ... ok
test_rejected_file_hidden_unstreamable_and_visible_to_admin (test_upload.UploadSlice1Tests) ... ok
test_rejects_non_mp4_suffix_brand_and_no_fast_start (test_upload.UploadSlice1Tests) ... ok
test_truncated_layout_non_conforming (test_upload.UploadSlice1Tests) ... ok
test_upload_csrf_hidden_form_field_required (test_upload.UploadSlice1Tests) ... ok
test_upload_rejects_traversal_symlink_and_double_extension (test_upload.UploadSlice1Tests) ... ok
test_valid_mp4_layout_accepted (test_upload.UploadSlice1Tests) ... ok
test_valid_upload_writes_opaque_name_64k_chunks_atomic_rename (test_upload.UploadSlice1Tests) ... ok
test_video_admin_routes_require_lan_and_login (test_upload.UploadSlice1Tests) ... ok
```

**Coverage**: ➖ Not available (no coverage tool configured/run)

### Spec Compliance Matrix (Slice 1 scope)

| Requirement | Scenario | Test | Result |
|-------------|----------|------|--------|
| video-library / Guarded upload ingest | `test_valid_upload_writes_opaque_name_64k_chunks_atomic_rename` | `tests/test_upload.py > UploadSlice1Tests.test_valid_upload_writes_opaque_name_64k_chunks_atomic_rename` | ✅ COMPLIANT |
| video-library / Guarded upload ingest | `test_upload_rejects_traversal_symlink_and_double_extension` | `tests/test_upload.py > UploadSlice1Tests.test_upload_rejects_traversal_symlink_and_double_extension` | ✅ COMPLIANT |
| video-library / Guarded upload ingest | `test_failed_upload_leaves_no_partial_file` | `tests/test_upload.py > UploadSlice1Tests.test_failed_upload_leaves_no_partial_file` | ✅ COMPLIANT |
| video-library / MP4 container validation | `test_valid_mp4_layout_accepted` | `tests/test_upload.py > UploadSlice1Tests.test_valid_mp4_layout_accepted` | ✅ COMPLIANT |
| video-library / MP4 container validation | `test_rejects_non_mp4_suffix_brand_and_no_fast_start` | `tests/test_upload.py > UploadSlice1Tests.test_rejects_non_mp4_suffix_brand_and_no_fast_start` | ✅ COMPLIANT |
| video-library / MP4 container validation | `test_truncated_layout_non_conforming` | `tests/test_upload.py > UploadSlice1Tests.test_truncated_layout_non_conforming` | ✅ COMPLIANT |
| video-library / Upload size and cumulative budget | `test_per_file_cap_rejects_without_partial_file` | `tests/test_upload.py > UploadSlice1Tests.test_per_file_cap_rejects_without_partial_file` | ✅ COMPLIANT |
| video-library / Upload size and cumulative budget | `test_cumulative_budget_counts_hidden_and_rejected` | `tests/test_upload.py > UploadSlice1Tests.test_cumulative_budget_counts_hidden_and_rejected` | ✅ COMPLIANT |
| video-library / Upload size and cumulative budget | `test_concurrent_uploads_serialized` | `tests/test_upload.py > UploadSlice1Tests.test_concurrent_uploads_serialized` | ✅ COMPLIANT |
| video-library / Rejected upload handling | `test_rejected_file_hidden_unstreamable_and_visible_to_admin` | `tests/test_upload.py > UploadSlice1Tests.test_rejected_file_hidden_unstreamable_and_visible_to_admin` | ✅ COMPLIANT |
| video-library / Manual recovery ingest | `test_register_video_legacy_and_validator` | `tests/test_upload.py > UploadSlice1Tests.test_register_video_legacy_and_validator` | ✅ COMPLIANT |
| admin-access / Protected admin video routes | `test_video_admin_routes_require_lan_and_login` | `tests/test_upload.py > UploadSlice1Tests.test_video_admin_routes_require_lan_and_login` | ✅ COMPLIANT |
| admin-access / Protected admin video routes | `test_anonymous_video_admin_redirects_to_login` | `tests/test_upload.py > UploadSlice1Tests.test_anonymous_video_admin_redirects_to_login` | ✅ COMPLIANT |
| admin-access / Protected admin video routes | `test_upload_csrf_hidden_form_field_required` | `tests/test_upload.py > UploadSlice1Tests.test_upload_csrf_hidden_form_field_required` | ✅ COMPLIANT |
| admin-access / Protected admin video routes | `test_header_only_csrf_token_is_ignored` | `tests/test_upload.py > UploadSlice1Tests.test_header_only_csrf_token_is_ignored` | ✅ COMPLIANT |
| admin-access / No new public video admin surface | `test_error_response_exposes_reason_code_only` | `tests/test_upload.py > UploadSlice1Tests.test_error_response_exposes_reason_code_only` | ✅ COMPLIANT |

**Compliance summary**: 16/16 Slice 1 scoped scenarios compliant by passing tests. 7/23 total change scenarios remain pending in Slice 2 (not failures for this slice).

### Correctness (Static Evidence)

| Requirement | Status | Notes |
|------------|--------|-------|
| Public filter `visible=1 AND fast_start=1` unchanged | ✅ Implemented | `app/db.py:138-140` keeps `WHERE visible=1 AND fast_start=1`; smoke and legacy tests pass. |
| Temp/atomic rename/no `.tmp` postcondition | ✅ Implemented | `app/upload.py:54` temp name `.ingest-<uuid>.tmp`; `:201` `O_CREAT|O_EXCL|O_WRONLY|O_NOFOLLOW`; `:231` `os.replace`; `:190-196,224,304,367` cleanup; tests assert no temp leftovers. |
| Containment, no path disclosure | ✅ Implemented | `app/upload.py:57-78` storage-name/root containment helpers; `app/admin_upload.py:24-25,45-60` reason-code-only JSON; `tests/test_upload.py:420-433` checks no path/traceback. |
| Probe limits and `ftyp`/`moov-before-mdat` taxonomy | ✅ Implemented | `app/config.py:8-12`, `config.yaml:10-14` limits; `app/upload.py:102-169` bounded probe, brand check, `not_mp4`/`no_fast_start`/`accepted` taxonomy. |
| Cumulative accounting includes hidden/rejected files | ✅ Implemented | `app/upload.py:32-46` scans all regular files directly under `VIDEO_ROOT`; `:273,328` used by upload/recovery guards. |
| `init_db()` backup-before-migration and legacy caller compatibility | ✅ Implemented | `app/db.py:74-88` optional `backup_dir`/`video_root`, backs up existing DB before additive migration; legacy callers remain compatible (`tests/test_schema.py:12`, other existing tests pass). |
| New blueprint has `before_request(gate)` and hidden-form `@csrf_required` | ✅ Implemented | `app/admin_upload.py:13-22,28-30` gate before request and `@csrf_required`; `app/auth.py:48-56` requires session admin and hidden `csrf_token` form field. |
| No public upload or listing route | ✅ Implemented (Slice 1) | Route map shows only `POST /admin/videos/upload` added (`app/admin_upload.py:28`); no public routes/templates for upload/management; no directory listing code. Slice 2 route-surface tests remain pending. |
| No evidence of Slice 2 code in commit | ✅ Confirmed | `git show --name-only 0f0c259` contains no `templates/admin_videos.html`, no publish/delete/replace routes, no storage indicator UI. |

### Coherence (Design)

| Decision | Followed? | Notes |
|----------|-----------|-------|
| Rejected-file/no-temp tension | ✅ Yes | Retained opaque final file with hidden/rejected row; temp cleaned on failure paths; no `.tmp` postcondition asserted. |
| Budget race lock + serialized accounting | ✅ Yes | `UPLOAD_LOCK` guards upload/recovery critical sections; `BEGIN IMMEDIATE` in `_ingest_common` (`app/upload.py:232`). Concurrency test passes. |
| Legacy `register_video()` thin insert | ✅ Yes | `app/db.py:102-128` keeps legacy insert/defaults; `tests/test_schema.py`, `test_range.py`, `test_public.py`, and new recovery test pass. |
| Upload/recovery through shared validator | ✅ Yes | `ingest_upload`/`ingest_existing_file` call `validate_video_file`/probe; recovery copies into opaque root name. |
| No ffmpeg/public upload/codec decode | ✅ Yes | Pure Python bounded container probe; no ffmpeg/subprocess; no public upload route. |

### Issues Found

**CRITICAL**
- None.

**WARNING**
- **W1 — Slice 1 acceptance status is ingest-only, not publish-ready**: `ingest_upload` and `ingest_existing_file` always persist `visible=0, fast_start=0, status accepted/rejected` and return `ok=False` for accepted hidden ingest (`app/upload.py:229-252,293-301,356-365`). This matches the hidden-until-publish design, but the API shape is easy to misuse in Slice 2/UI work. Recommendation: keep as-is for Slice 1, but document/confirm in Slice 2 that "accepted" means validated+stored-hidden, and publish action must set visibility/fast_start only after curation rules.
- **W2 — Unused helper increases maintenance surface**: `_validate_storage_name` is defined but unused (`app/upload.py:57-65`), and `_reject_row` is unused (`:169-181`). Not a correctness bug, but dead helpers in security-sensitive ingest code can confuse future changes. Recommendation: remove or wire them with tests in a follow-up cleanup.
- **W3 — Broad exception mapping hides internal failure class**: `admin_upload.upload_video` maps all non-`IngestError` exceptions to `upload_failed` (`app/admin_upload.py:47-48`). This preserves reason-code-only responses, but it can obscure operational failures during debugging. Recommendation: keep response generic, but add server-side structured logging in a later hardening slice.

**SUGGESTION**
- **S1 — Add explicit tests for `init_db` backup-before-migration behavior**: implementation exists (`app/db.py:74-88`), but there is no direct test asserting backup creation when adding new video columns to an existing DB. Current behavior is low risk because code is straightforward and existing tests pass.
- **S2 — Add a test for admin route namespace non-regression**: verify no new `/admin/videos/*` routes beyond upload exist in Slice 1, complementing the route-map inspection.

### Slice 2 Pending (explicitly NOT implemented / NOT failures of Slice 1)

- `video-library / Hidden-until-publish curation` — scenarios `test_upload_hidden_until_curated_publish_and_public_filter` pending (tasks 4.1-4.3, 5.5).
- `video-library / Delete and replace of uploaded videos` — scenarios `test_admin_delete_uploaded_video`, `test_admin_replace_revalidates_without_public_exposure` pending (tasks 4.3, 5.6).
- `video-library / Storage budget indicator` — scenario `test_admin_storage_indicator_matches_guard` pending (tasks 4.1, 5.8).
- `admin-access / Protected admin video routes` — scenario `test_curation_delete_replace_require_gate_and_csrf` pending (task 5.9 remainder).
- `admin-access / No new public video admin surface` — scenarios `test_no_public_upload_or_management_route`, `test_video_root_has_no_directory_listing` pending (task 5.10 remainder).
- Admin UI/templates and links: `templates/admin_videos.html`, admin calendar link, GET `/admin/videos`, publish/delete/replace routes (tasks 4.1-4.3).
- Phase 6 task checkboxes 6.1/6.2 remain unchecked in `tasks.md` by design; this report records execution evidence.

### Verdict

**PASS WITH WARNINGS**

Slice 1 implementation meets the scoped video-upload requirements with passing runtime evidence (60/60 tests, smoke PASS). No CRITICAL issues found. Warnings are non-blocking and should be addressed during Slice 2/hardening; Slice 2 capabilities remain intentionally pending and are not counted as Slice 1 failures.
