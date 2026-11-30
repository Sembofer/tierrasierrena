```yaml
schema: gentle-ai.verify-result/v1
evidence_revision: sha256:f6b2ebfb4153e3c9ef1c76ce4f3f566f675a28fc15be3f3a5aeabfeaf696c26c
verdict: pass
blockers: 0
critical_findings: 0
requirements: 10/10
scenarios: 23/23
test_command: .venv/bin/python -m unittest discover -s tests
test_exit_code: 0
test_output_hash: sha256:a3a5a6bdd5b635d6585dacb19cd4d073f1e4b8d8c6febaad264776338b5f721b
build_command: bash tests/smoke_range.sh
build_exit_code: 0
build_output_hash: sha256:5123220e86488508739033a948351932e80660b7825e6b080c310c06afcde396
```

## Verification Report

**Change**: video-upload (FINAL — Slice 1 + Slice 2)
**Version**: N/A
**Mode**: Standard (`strict_tdd: false`; strict-TDD module not loaded)
**Scope**: All 10 ADDED requirements and all 23 scenarios across `video-library` and `admin-access`

### Validation Note

`gentle-ai sdd-verify-validate` was checked and is **not available**: `gentle-ai` resolves to `/mnt/ssd/gentle-ai/bin/gentle-ai`, but invoking `sdd-verify-validate` returns `Error: unknown command "sdd-verify-validate"`. No native `sdd-*` CLI exists in gentle-ai 4.3.1 for this project. This report therefore is **artifact-based verification evidence only** and is **not** a native validator admission record or native attestation. No native attestation was fabricated. This supersedes the prior Slice-1-only report at the same path/topic key.

`evidence_revision` is `sha256(test_output_bytes || smoke_output_bytes)` = `sha256(167 bytes || 79 bytes)`, computed from the exact raw stdout+stderr bytes whose individual hashes appear in the envelope.

### Completeness

| Metric | Value |
|--------|-------|
| Tasks total | 23 (1.1–6.2) |
| Tasks complete | 23 |
| Tasks incomplete | 0 |
| Requirements total / verified | 10 / 10 |
| Scenarios total / compliant | 23 / 23 |

All checkboxes 1.1, 1.2, 2.1–2.4, 3.1, 3.2, 4.1–4.3, 5.1–5.10, 6.1, 6.2 are `[x]` in both `openspec/changes/video-upload/tasks.md` and Engram `sdd/video-upload/tasks` (#190). No unchecked task blocks verification.

### Build & Tests Execution

**Build / runtime harness**: ✅ Passed (exit 0)
```text
Command: bash tests/smoke_range.sh
Exit code: 0
Output (exact):
PASS: 206 exact bytes/headers, 416, 200, and opaque-ID denial (smoke_range.sh)
Output hash: sha256:5123220e86488508739033a948351932e80660b7825e6b080c310c06afcde396
```

**Tests**: ✅ 68 passed / ❌ 0 failed / ⚠️ 0 skipped (exit 0)
```text
Command: .venv/bin/python -m unittest discover -s tests
Exit code: 0
Output (exact):
....................................................................
----------------------------------------------------------------------
Ran 68 tests in 4.580s

OK
Output hash: sha256:a3a5a6bdd5b635d6585dacb19cd4d073f1e4b8d8c6febaad264776338b5f721b
```

Verbose re-run: `.venv/bin/python -m unittest discover -s tests -v` → exit 0, `Ran 68 tests in 4.647s — OK`, hash `sha256:4b1e63979239a85e13a75fb21a9e438fd2dc7b6730b373e46593433da436bfe0`. All 24 `test_upload` cases reported `ok`: 16 `UploadSlice1Tests`, 7 `UploadSlice2Tests`, and 1 W3 regression.

**Test distribution**: 44 legacy + 16 Slice 1 + 7 Slice 2 + 1 W3 regression = **68**.
**Coverage**: ➖ Not available (no coverage tool configured or run).

### Spec Compliance Matrix

All 23 scenarios are backed by a covering test that **passed at runtime** in the verbose run.

| Requirement | Scenario | Test | Result |
|-------------|----------|------|--------|
| video-library / Guarded upload ingest | `test_valid_upload_writes_opaque_name_64k_chunks_atomic_rename` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |
| video-library / Guarded upload ingest | `test_upload_rejects_traversal_symlink_and_double_extension` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |
| video-library / Guarded upload ingest | `test_failed_upload_leaves_no_partial_file` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |
| video-library / MP4 container validation | `test_valid_mp4_layout_accepted` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |
| video-library / MP4 container validation | `test_rejects_non_mp4_suffix_brand_and_no_fast_start` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |
| video-library / MP4 container validation | `test_truncated_layout_non_conforming` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |
| video-library / Upload size and cumulative budget | `test_per_file_cap_rejects_without_partial_file` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |
| video-library / Upload size and cumulative budget | `test_cumulative_budget_counts_hidden_and_rejected` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |
| video-library / Upload size and cumulative budget | `test_concurrent_uploads_serialized` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |
| video-library / Rejected upload handling | `test_rejected_file_hidden_unstreamable_and_visible_to_admin` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |
| video-library / Hidden-until-publish curation | `test_upload_hidden_until_curated_publish_and_public_filter` | `test_upload.py > UploadSlice2Tests` | ✅ COMPLIANT |
| video-library / Delete and replace of uploaded videos | `test_admin_delete_uploaded_video` | `test_upload.py > UploadSlice2Tests` | ✅ COMPLIANT |
| video-library / Delete and replace of uploaded videos | `test_admin_replace_revalidates_without_public_exposure` | `test_upload.py > UploadSlice2Tests` | ✅ COMPLIANT |
| video-library / Manual recovery ingest | `test_register_video_legacy_and_validator` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |
| video-library / Storage budget indicator | `test_admin_storage_indicator_matches_guard` | `test_upload.py > UploadSlice2Tests` | ✅ COMPLIANT |
| admin-access / Protected admin video routes | `test_video_admin_routes_require_lan_and_login` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |
| admin-access / Protected admin video routes | `test_anonymous_video_admin_redirects_to_login` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |
| admin-access / Protected admin video routes | `test_upload_csrf_hidden_form_field_required` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |
| admin-access / Protected admin video routes | `test_header_only_csrf_token_is_ignored` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |
| admin-access / Protected admin video routes | `test_curation_delete_replace_require_gate_and_csrf` | `test_upload.py > UploadSlice2Tests` | ✅ COMPLIANT |
| admin-access / No new public video admin surface | `test_no_public_upload_or_management_route` | `test_upload.py > UploadSlice2Tests` | ✅ COMPLIANT |
| admin-access / No new public video admin surface | `test_video_root_has_no_directory_listing` | `test_upload.py > UploadSlice2Tests` | ✅ COMPLIANT |
| admin-access / No new public video admin surface | `test_error_response_exposes_reason_code_only` | `test_upload.py > UploadSlice1Tests` | ✅ COMPLIANT |

**Compliance summary**: 23/23 scenarios compliant; 10/10 requirements verified.

### Correctness (Static Evidence)

| Requirement | Status | File:line evidence |
|-------------|--------|--------------------|
| Guarded upload ingest: opaque name, ≤64 KiB chunks, atomic rename, no temp | ✅ Implemented | `app/upload.py:49-54` opaque/`.ingest-*.tmp`; `:227-254` chunked stream with `O_CREAT\|O_EXCL\|O_WRONLY\|O_NOFOLLOW` at `:229` and cleanup at `:251-253`; `:261` `os.replace`; `:295-333` locked lifecycle |
| MP4 container validation: suffix, `ftyp`, bounded boxes, `moov` before `mdat`, truncation | ✅ Implemented | `app/upload.py:103-125` bounded atom header; `:128-186` probe with `ftyp` brand set at `:14`, box/byte limits at `:146`, `no_fast_start` at `:182-183`; `:189-195` suffix check |
| Size/cumulative budget incl. hidden/rejected, serialized | ✅ Implemented | `app/upload.py:13` `UPLOAD_LOCK`; `:32-46` accounting over all regular files; `:93-100` defaults; `:237-248` caps; `:295` and `:353` lock scope; `:262,447,477,508` `BEGIN IMMEDIATE` |
| Rejected upload hidden, unstreamable, reason visible to admin | ✅ Implemented | `app/upload.py:304-312,320-327` hidden rejected rows; `app/db.py:143-146` public filter `visible=1 AND fast_start=1`; `app/admin_upload.py:30-43,62-80` reason labels in admin list; `templates/admin_videos.html:28-30` |
| Hidden-until-publish curation; only conforming accepted rows published | ✅ Implemented | `app/upload.py:424-462` re-probe at `:442-446`, guarded `UPDATE ... ingest_status='accepted' AND ingest_reason='accepted'` at `:448-452`, `visible=1, fast_start=1` at `:449`; rejected row publishes rejected at `:437-438`; `app/db.py:143-146` |
| Delete and replace with containment, validate-before-swap, failed swap intact | ✅ Implemented | `app/upload.py:77-90` `stored_file_path` containment; `:465-493` delete row + owned file only; `:399-421` `stage_video_file` validates before mutation; `:496-530` swap under lock after full validation; `app/admin_upload.py:164-186` old-file size accounting and failure path |
| Manual `register_video()` compatibility + shared validator | ✅ Implemented | `app/db.py:102-128` thin insert with defaults; `app/upload.py:336-396` `ingest_existing_file` via shared `validate_video_file` at `:378-381` |
| Storage indicator from guard accounting | ✅ Implemented | `app/admin_upload.py:69-77` uses `video_storage_used_bytes`; `templates/admin_videos.html:9-12` `data-used-bytes`/`data-available-bytes`; same function as guard (`app/upload.py:32-46`) |
| LAN gate + session + hidden-form CSRF on every admin video route | ✅ Implemented | `app/admin_upload.py:46-55` `gate()`/`before_request(gate)`; `:62,83,116,133,150` all five routes; `:84,117,134,151` `@csrf_required`; `app/auth.py:48-56` form-only token via `request.form.get("csrf_token")` at `:53`; off-LAN `403` at `:49-50`, anon redirect at `:51-52` |
| No public upload/listing route; reason-code-only errors | ✅ Implemented | `app/admin_upload.py:58-59` `_reason_response`; `:100-104,125-129,142-146,182-186` generic errors logged and mapped to reason codes; route map inspection shows no non-`/admin` upload/publish/delete/replace/videos rule; no directory-listing code; no path/stack trace in responses (`tests/test_upload.py:422-435,646-649,670-675`) |

No `.tmp` files remained after execution (`find data -name '*.tmp' -o -name '.ingest-*'` returned empty). No `ffmpeg`, `subprocess`, `os.system`, or `Popen` reference exists in `app/`, `templates/`, or `config.yaml`. No dependency/requirements file changed between `a98d23b` and `b074ced`; no new Python packages.

### Coherence (Design)

| Decision | Followed? | Evidence |
|----------|-----------|----------|
| Rejected-file/no-temp tension | ✅ Yes | `app/upload.py:218-224,251-253,261,304-327`; no `.tmp` after runtime |
| Budget race: `UPLOAD_LOCK` + `BEGIN IMMEDIATE` + shared accounting | ✅ Yes | `app/upload.py:13,32-46,295,353,262,447,477,508`; concurrency test passes |
| Thin legacy `register_video()`, shared validator for ingest/recovery | ✅ Yes | `app/db.py:102-128`; `app/upload.py:336-396` |
| Replace validates fully before mutation; failure leaves old row/file | ✅ Yes | `app/upload.py:399-421,496-530`; `tests/test_upload.py:523-558` |
| Delete touches only owned opaque files; legacy untouched | ✅ Yes | `app/upload.py:77-90,465-493`; `tests/test_upload.py:496-521` |
| Additive schema with backup before migration | ✅ Yes | `app/db.py:40-45,54-100,74-88` |
| Gate + hidden CSRF for all admin video routes; no header-only token | ✅ Yes | `app/admin_upload.py:46-55,62-80,83-187`; `app/auth.py:48-56` |
| No ffmpeg / public upload / codec decode; container-layout probe only | ✅ Yes | `app/upload.py:128-195`; route map and grep inspection |

### Slice 1 Warnings — Resolution in `b074ced`

| Warning | Status | Evidence |
|---------|--------|----------|
| W1 — accepted ingest hidden, not publish-ready | ✅ Resolved | `app/upload.py:424-462` publishes only accepted + re-probed rows; `templates/admin_videos.html:31-35` shows publish only for accepted hidden rows; `tests/test_upload.py:468-493` proves rejected publish returns `not_conforming` and only published rows appear on `/` and `/v/<id>` |
| W2 — unused security-adjacent helpers | ✅ Resolved | `_validate_storage_name` now called at `app/upload.py:82` (`stored_file_path`) and `:260` (`_ingest_common`); `_reject_row` removed and replaced by shared `_insert_row` at `:198-209`; repository-wide grep finds no `_reject_row` |
| W3 — broad `upload_failed` mapping without logging | ✅ Resolved | `app/admin_upload.py:103,128,145,185` call `current_app.logger.exception(...)`; client bodies remain reason-code-only; `tests/test_upload.py:659-675` asserts server log contains `video ingest failed` while response has no exception text or path |

### Issues Found

**CRITICAL**
- None. All 10 requirements and 23 scenarios have passing runtime evidence; no failing or untested scenario.

**WARNING**
- None. W1/W2/W3 from the Slice 1 report are verified resolved in `b074ced`. The maintainer-accepted `size:exception` for Slice 2 is a delivery decision, not a code finding, and is intentionally not reported here.

**SUGGESTION**
- S1 — Non-blocking: no direct unit test asserts the `init_db()` backup-before-migration branch on a pre-existing DB with missing video columns (`app/db.py:74-88`). Implementation is straightforward and legacy tests pass; this was intentionally deferred to honor the Slice 2 "at most one warning regression" test constraint.

### Final-State Facts for Archive

- Commits: `0f0c259` `feat(upload): add guarded admin video ingest core` (Slice 1) and `b074ced` `feat(upload): add admin curation UI and guarded publish flow` (Slice 2) on `main`; working tree clean at `b074ced`.
- Tests: 68 passed (44 legacy + 16 Slice 1 + 7 Slice 2 + 1 W3 regression); exit 0.
- Runtime harness: `bash tests/smoke_range.sh` PASS (206 exact bytes/headers, 416, 200, opaque-ID denial); exit 0.
- Warnings W1/W2/W3 resolved in `b074ced`; no CRITICAL and no WARNING remain.
- No native attestation: `sdd-verify-validate` is unavailable in gentle-ai 4.3.1; this is artifact-based evidence only.
- No `.tmp` leftovers, no path disclosure, no directory listing, no ffmpeg, no new Python packages.
- Archive readiness: **safe to archive**.

### Verdict

**PASS**

Full-change verification passed: 10/10 requirements and 23/23 scenarios are compliant with passing runtime evidence (68/68 tests, smoke PASS), all 23 tasks are complete, and the Slice 1 warnings are resolved.
