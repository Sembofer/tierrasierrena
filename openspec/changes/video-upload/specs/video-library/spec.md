# Delta for video-library

## ADDED Requirements

### Requirement: Guarded upload ingest

Uploads MUST write under `VIDEO_ROOT` with one opaque component, stream in ≤64 KiB chunks, commit by atomic rename, and leave no temp file on failure. Containment MUST hold; errors MUST show reason codes only.

#### Scenario: test_valid_upload_writes_opaque_name_64k_chunks_atomic_rename
- GIVEN a valid MP4 from a LAN admin
- WHEN ingested
- THEN one opaque component under `VIDEO_ROOT`, ≤64 KiB chunks, atomic rename

#### Scenario: test_upload_rejects_traversal_symlink_and_double_extension
- GIVEN traversal, symlinks, or double extensions
- WHEN uploaded
- THEN refused; containment holds; no path disclosed

#### Scenario: test_failed_upload_leaves_no_partial_file
- GIVEN a mid-stream failure
- WHEN the request ends
- THEN no temp file; reason code only

### Requirement: MP4 container validation

Validation MUST check the `.mp4` suffix and `ftyp` brand bytes, then boundedly scan top-level atoms requiring `moov` before `mdat`. Truncated or undecidable layouts MUST be non-conforming. Codec-level H.264/AAC decode is NOT guaranteed.

#### Scenario: test_valid_mp4_layout_accepted
- GIVEN a recognized `ftyp` and `moov` before `mdat`
- WHEN validated
- THEN conforming; eligible for hidden ingest

#### Scenario: test_rejects_non_mp4_suffix_brand_and_no_fast_start
- GIVEN `.exe`, double extensions, non-MP4 bytes, or `mdat` before `moov`
- WHEN validated
- THEN `not_mp4` or `no_fast_start` applies, ignoring declared MIME

#### Scenario: test_truncated_layout_non_conforming
- GIVEN truncated atoms or an out-of-bounds scan
- WHEN validated
- THEN non-conforming; no codec claim

### Requirement: Upload size and cumulative budget

Ingest MUST cap files at 2 GiB and cumulative bytes at 40 GiB across ALL regular files under `VIDEO_ROOT`, including hidden/rejected files. Concurrent ingests MUST be serialized; rejection MUST leave no temp file.

#### Scenario: test_per_file_cap_rejects_without_partial_file
- GIVEN an upload over 2 GiB
- WHEN the cap is reached
- THEN hidden `oversize` row; no temp file

#### Scenario: test_cumulative_budget_counts_hidden_and_rejected
- GIVEN hidden/rejected files under `VIDEO_ROOT`
- WHEN adding bytes past 40 GiB
- THEN `budget_exceeded`; bytes stay within budget

#### Scenario: test_concurrent_uploads_serialized
- GIVEN two uploads near the limit
- WHEN both run
- THEN serialized; budget never exceeded

### Requirement: Rejected upload handling

Rejected files MUST stay hidden on disk (`visible=0`, `fast_start=0`) with a reason from `oversize|budget_exceeded|not_mp4|no_fast_start`. They MUST NOT be listed publicly or streamed via `/v/<id>`; admin status MUST show the reason.

#### Scenario: test_rejected_file_hidden_unstreamable_and_visible_to_admin
- GIVEN a rejected file retained on disk
- WHEN visitors use `/` or `/v/<id>`, or an admin opens the list
- THEN public reads are denied; reason shown, no path

### Requirement: Hidden-until-publish curation

Uploads MUST start hidden; publish MUST follow title/performer/order review. Only `visible=1 AND fast_start=1` rows MUST appear on `/` or `/v/<id>`.

#### Scenario: test_upload_hidden_until_curated_publish_and_public_filter
- GIVEN unreviewed uploads and rows with `visible=0` or `fast_start=0`
- WHEN catalog/stream routes are read
- THEN hidden until publish; only `visible=1 AND fast_start=1` are listed or streamed

### Requirement: Delete and replace of uploaded videos

Admins MUST be able to delete or replace uploads with containment and no-path-disclosure preserved. Replacement MUST revalidate fully and MUST NOT make a rejected file public.

#### Scenario: test_admin_delete_uploaded_video
- GIVEN an uploaded row and its file
- WHEN deleted by an admin
- THEN both are removed; other catalog files untouched

#### Scenario: test_admin_replace_revalidates_without_public_exposure
- GIVEN a replacement with invalid bytes
- WHEN replacement completes
- THEN row stays hidden with reason, never streamable via `/v/<id>`

### Requirement: Manual recovery ingest

`register_video()` MUST stay usable for synthetic-payload callers and MUST route through the shared validator before visibility.

#### Scenario: test_register_video_legacy_and_validator
- GIVEN an existing synthetic-payload caller
- WHEN `register_video()` is invoked
- THEN legacy insert succeeds; shared validator governs visibility

### Requirement: Storage budget indicator

The admin panel MUST show used and available budget from the guard's accounting.

#### Scenario: test_admin_storage_indicator_matches_guard
- GIVEN hidden and rejected files under `VIDEO_ROOT`
- WHEN an admin opens the panel
- THEN used/available values match the guard's cumulative accounting
