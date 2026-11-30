# Tasks: Admin video upload

## Review Workload Forecast

| Field | Value |
|---|---|
| Estimated changed lines | Slice 1: 360-420; Slice 2: 260-320; total 620-740 |
| 400-line budget risk | High |
| Chained PRs recommended | Yes |

Decision needed before apply: Yes
Chained PRs recommended: Yes
Chain strategy: stacked-to-main
400-line budget risk: High

Recommendation (ask-on-risk): apply only Slice 1 first under `stacked-to-main` unless the user chooses otherwise; do not apply Slice 2 without re-checking the budget. No PR (no remote): stacked slices are work-unit commits on `main`.

### Suggested Work Units

| Unit | Start → Finish | Focused test | Runtime harness | Rollback boundary |
|---|---|---|---|---|
| 1 | `main` a98d23b → guarded ingest core, D4 closed | `.venv/bin/python -m unittest discover -s tests` | `bash tests/smoke_range.sh` | Revert commit 1; restore timestamped DB backup; remove upload-owned files |
| 2 | Unit 1 → admin UI, curation, storage indicator | same + `bash tests/smoke_range.sh` | Stream via `/v/<id>` | Revert commit 2 only |

## Phase 1: Config and schema seams (Slice 1)

- [x] 1.1 `app/config.py`, `config.yaml`: add `MAX_UPLOAD_BYTES`, `VIDEO_LIBRARY_BUDGET_BYTES`, `UPLOAD_CHUNK_SIZE=65536`, `MP4_PROBE_MAX_BYTES`, `MP4_PROBE_MAX_BOXES`; test overrides.
- [x] 1.2 `app/db.py`: `backup_db()` first; add `ingest_status`, `ingest_reason`, `file_size_bytes`, `source_kind`; backfill; admin query; keep `visible=1 AND fast_start=1` filter.

## Phase 2: Probe, accounting, ingest helpers (Slice 1, new `app/upload.py`)

- [x] 2.1 `validate_video_file()`/`probe_mp4()`: suffix, `ftyp`, bounded boxes, `moov` before `mdat`; truncated non-conforming. Threat RED: 5.1; git/commit/PR N/A.
- [x] 2.2 `video_storage_used_bytes()` + `UPLOAD_LOCK`: 2 GiB/40 GiB caps include hidden/rejected; `BEGIN IMMEDIATE`.
- [x] 2.3 `ingest_upload()`/`ingest_existing_file()`: `.ingest-<uuid>.tmp`, `O_CREAT|O_EXCL|O_NOFOLLOW`, 64 KiB chunks, atomic rename, no temp, hidden reject row.
- [x] 2.4 `register_video()` thin, optional metadata; break-glass uses shared validator.

## Phase 3: Upload routes and wiring (Slice 1)

- [x] 3.1 New `app/admin_upload.py`: POST `/admin/videos/upload` with `bp.before_request(gate)`, `@csrf_required`, reason codes, no listing.
- [x] 3.2 `app/__init__.py`: register `admin_upload`.

## Phase 4: Admin UI and curation (Slice 2)

- [x] 4.1 New `templates/admin_videos.html`: multipart form, hidden `csrf_token`, status/reasons, used/available in neutral Spanish.
- [x] 4.2 `templates/admin_calendar.html`: link to `/admin/videos`.
- [x] 4.3 `app/admin_upload.py`, `app/db.py`: GET `/admin/videos`; publish/delete/replace with gate+CSRF, validate-before-swap, containment.

## Phase 5: Tests (new `tests/test_upload.py`; commit each group with its slice)

- [x] 5.1 Guarded upload ingest: test_valid_upload_writes_opaque_name_64k_chunks_atomic_rename; test_upload_rejects_traversal_symlink_and_double_extension; test_failed_upload_leaves_no_partial_file.
- [x] 5.2 MP4 container validation: test_valid_mp4_layout_accepted; test_rejects_non_mp4_suffix_brand_and_no_fast_start; test_truncated_layout_non_conforming.
- [x] 5.3 Upload size and cumulative budget: test_per_file_cap_rejects_without_partial_file; test_cumulative_budget_counts_hidden_and_rejected; test_concurrent_uploads_serialized.
- [x] 5.4 Rejected upload handling: test_rejected_file_hidden_unstreamable_and_visible_to_admin.
- [x] 5.5 Hidden-until-publish curation: test_upload_hidden_until_curated_publish_and_public_filter.
- [x] 5.6 Delete and replace of uploaded videos: test_admin_delete_uploaded_video; test_admin_replace_revalidates_without_public_exposure.
- [x] 5.7 Manual recovery ingest: test_register_video_legacy_and_validator.
- [x] 5.8 Storage budget indicator: test_admin_storage_indicator_matches_guard.
- [x] 5.9 Protected admin video routes: test_video_admin_routes_require_lan_and_login; test_anonymous_video_admin_redirects_to_login; test_upload_csrf_hidden_form_field_required; test_header_only_csrf_token_is_ignored; test_curation_delete_replace_require_gate_and_csrf. (All five complete: Slice 1 auth/CSRF subset plus Slice 2 curation/delete/replace coverage.)
- [x] 5.10 No new public video admin surface: test_no_public_upload_or_management_route; test_video_root_has_no_directory_listing; test_error_response_exposes_reason_code_only. (All three complete: Slice 1 reason-code test plus Slice 2 public/listing route tests.)

## Phase 6: Verification

- [x] 6.1 Run `.venv/bin/python -m unittest discover -s tests`, then `bash tests/smoke_range.sh`.
- [x] 6.2 Confirm 10 requirements/23 scenarios, D4 closed, 44 legacy tests, no `.tmp`/path disclosure. Verification: 68 tests pass (44 legacy + 16 Slice 1 + 7 Slice 2 + 1 W3 regression); all 23 scenarios mapped; no `.tmp` or path disclosure in responses or smoke output.
