# Design: Admin video upload

## Context
Close D4 with guarded admin ingest. Reuse LAN gate, session+hidden CSRF, `VIDEO_ROOT`, `/v/<id>`, public filter `visible=1 AND fast_start=1`. No ffmpeg/public upload/codec decode.

## Decisions
| Decision | Choice | Rejected | Why |
|---|---|---|---|
| Rejected-file/no-temp tension | Write to `VIDEO_ROOT/.ingest-<uuid>.tmp` (`O_CREAT|O_EXCL|O_NOFOLLOW`, 64 KiB chunks). On failure after bytes written, `os.replace` temp to final opaque `VIDEO_ROOT/<uuid>.mp4`, register hidden row, unlink temp if present. **No `.tmp` remains**. `oversize`/`budget_exceeded`: retain bytes up to cap, truncated, `visible=0,fast_start=0`, reason set, **never streamable**, budget-counted. `not_mp4`/`no_fast_start`: retain complete opaque file, same hidden flags. | Delete bytes; quarantine dir | Satisfies both specs: retained evidence on disk and no temp/partial artifact. |
| Budget race | `UPLOAD_LOCK=threading.Lock()` around critical section: `video_storage_used_bytes()` + cap decision + rename/commit + `BEGIN IMMEDIATE` DB write. Accounting sums regular files directly under `VIDEO_ROOT` (includes rejected; no dot-temp postcondition). | DB-only sum; fs lock | Single-process Flask; tests use tiny caps/barriers, no GiB alloc. |
| Legacy `register_video()` | Keep thin insert/signature; additive optional metadata defaults. No probe. Upload/recovery use `ingest_upload()`/`ingest_existing_file()` shared validator. | Probe inside legacy insert | Preserves 44 tests/smoke callers. |
| Replace | Validate/probe new temp fully before mutation. Failure: old row/file unchanged, reason code only. Success: lock+transaction swaps metadata, atomic replace; old file removed after DB commit. | Mutate-rollback | No exposure/data loss. |
| Delete | Delete DB row; remove file only for `source_kind in (upload,recovery)` opaque file under `VIDEO_ROOT`. Legacy file untouched. Resolve stored filename only. | Path-based delete | Containment + legacy safety. |

## Data Flow
`POST -> gate+csrf -> ingest_upload(): lock -> BEGIN IMMEDIATE -> stream .tmp -> per-file/cumulative guard -> probe_mp4() -> os.replace final -> INSERT hidden/reason/size/source_kind -> COMMIT`. Failures keep final opaque evidence, no `.tmp`.

## Data Model / Migration
Additive `videos` columns in `init_db()` when missing and DB exists: `backup_db()` timestamped copy first, then add `ingest_status TEXT NOT NULL DEFAULT 'legacy'`, `ingest_reason TEXT`, `file_size_bytes INTEGER NOT NULL DEFAULT 0`, `source_kind TEXT NOT NULL DEFAULT 'legacy'` (`legacy|upload|recovery`). Backfill `file_size_bytes` from file size or 0. Rollback: restore backup, revert code, remove upload/recovery-owned files, restart.

## Routes
| Method | Path | Auth | CSRF | Behavior |
|---|---|---|---|---|
| GET | `/admin/videos` | gate | no | List rows, reasons, used/available |
| POST | `/admin/videos/upload` | gate | hidden | Multipart ingest; reason code |
| POST | `/admin/videos/<id>/publish` | gate | hidden | Publish only conforming |
| POST | `/admin/videos/<id>/delete` | gate | hidden | Delete row; remove upload/recovery file |
| POST | `/admin/videos/<id>/replace` | gate | hidden | Validate-before-swap; failure keeps old |

Errors: off-LAN 403, anon redirect login, bad/missing CSRF 400/401 (`request.form`). No header-only CSRF, no listing, reason-code + neutral Spanish only.

## MP4 Probe
Bounded top-level walk: 8-byte header (`size:u32`,`type:4cc`), `size==1` => `largesize:u64`, `size==0` only final box. Require first `ftyp`; brands `{isom,iso2,mp41,mp42,avc1,M4V ,M4VP}`. Limits `MP4_PROBE_MAX_BYTES=8MiB`, `MP4_PROBE_MAX_BOXES=64`. `moov` before `mdat` => fast-start. Truncation/OOB/invalid/missing `ftyp`/exhaustion => non-conforming. Taxonomy: `not_mp4,no_fast_start,oversize,budget_exceeded`. Limitation: container layout only.

## Storage Indicator
`video_storage_used_bytes(video_root)` used by guard and admin UI; includes hidden/rejected retained files. UI shows used/available MiB/GiB in neutral Spanish.

## File Changes
| File | Action | Description |
|---|---|---|
| `app/upload.py` | Create | ingest/probe/accounting/lock/recovery |
| `app/admin_upload.py` | Create | blueprint/routes/reason responses |
| `app/db.py` | Modify | additive columns, backup-before-migrate, queries |
| `app/config.py` | Modify | `MAX_UPLOAD_BYTES`,`VIDEO_LIBRARY_BUDGET_BYTES`,`UPLOAD_CHUNK_SIZE`,`MP4_PROBE_MAX_BYTES`,`MP4_PROBE_MAX_BOXES` |
| `config.yaml` | Modify | same keys |
| `app/__init__.py` | Modify | register blueprint |
| `templates/admin_videos.html` | Create | form, hidden CSRF, status list, indicator |
| `templates/admin_calendar.html` | Modify | link to video admin |
| `tests/test_upload.py` | Create | guard/probe/budget/curation/delete/replace/indicator |

## Testing Strategy
| Layer | What | Approach |
|---|---|---|
| Unit | probe, containment, accounting, no-temp postcondition | synthetic `ftyp/moov/mdat` builder |
| Integration | gate/CSRF, hidden publish, public deny, delete/replace, indicator | Flask client + `create_app(overrides=...)` |
| Concurrency | budget race | 2 threads + `Barrier`, tiny caps; total <= budget |

Seams: override caps/probe/root/DB; no ffmpeg/browser/GiB. Legacy `register_video()` keeps 44 tests green.

## Threat Matrix
| Boundary | Cases | Applicability | Response | RED tests |
|---|---|---|---|---|
| Documentation-like paths | `requirements.txt`, executable-like, double extension | Applicable | opaque name; suffix+bytes probe; ignore client name | rejection/containment tests |
| Git repo selection | `git -C`, relative/absolute | N/A: no git/subprocess | — | — |
| Commit state | staged/commit -a/empty | N/A | — | — |
| Push state | tracking/first push/refspec | N/A | — | — |
| PR commands | `--head`, env prefix | N/A | — | — |

## Risks
| Risk | Likelihood | Mitigation |
|---|---|---|
| Missing gate/CSRF | Low | reuse gate+csrf_required; 403/302/400 tests |
| Accounting drift | Med | one accounting function for guard+indicator |
| Truncation confusion | Med | `oversize` reason, neutral Spanish "evidencia retenida, no reproducible" |
| >400-line review | High | two stacked slices; tasks guard lines |

## Spec Mapping
| Requirement | Design |
|---|---|
| video-library/Guarded upload ingest | temp stream, O_EXCL/NOFOLLOW, atomic rename, no-temp postcondition |
| video-library/MP4 container validation | bounded probe, brands/moov-before-mdat, taxonomy, limitation |
| video-library/Upload size and cumulative budget | lock+BEGIN IMMEDIATE, `video_storage_used_bytes`, caps include rejected |
| video-library/Rejected upload handling | final opaque retained file, hidden/unstreamable, reason |
| video-library/Hidden-until-publish curation | ingest hidden; publish only conforming; public filter unchanged |
| video-library/Delete and replace | upload/recovery delete; validate-before-swap; failure no exposure |
| video-library/Manual recovery ingest | thin `register_video()`; `ingest_existing_file()` validator |
| video-library/Storage budget indicator | same accounting in admin UI |
| admin-access/Protected admin video routes | gate+session+hidden CSRF; 403/redirect/400/401 |
| admin-access/No new public video admin surface | no public/listing; reason-code-only errors |
