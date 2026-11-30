# Tasks: tierrasierrena public site

## Review Workload Forecast

| Field | Value |
|---|---|
| Estimated changed lines | S1a ~480 + S1b ~240 + S2 ~320 + S3 ~290 = ~1,330 |
| 400-line budget risk | High |
| Chained PRs recommended | Yes |
| Suggested split | S1a → S1b → S2 → S3 |

Decision needed before apply: Yes
Chained PRs recommended: Yes
Chain strategy: stacked-to-main
400-line budget risk: High

Boundary: S1a schema/auth/Range | S1b public | S2 calendar/reservations | S3 promotions/comments. S1 split: Yes.

### Suggested Work Units

| Unit | Goal | Likely PR | Focused test command | Runtime harness | Rollback boundary |
|---|---|---|---|---|---|
| 1 | S1a foundation/auth/Range | PR 1 | `python3 -m unittest tests.test_schema tests.test_auth tests.test_range -v` | `bash tests/smoke_range.sh` (206/416/traversal/CSRF) | Revert S1a `app/*.py`, `requirements.txt`, `deploy/*`, `config.yaml`, tests; restore DB |
| 2 | S1b public reads | PR 2 | `python3 -m unittest tests.test_public -v` | N/A — unittest covers Jinja | Revert `app/public.py`, `templates/{base,catalog,calendar}.html`, `static/*`, `tests/test_public.py` |
| 3 | S2 calendar/reservations | PR 3 | `python3 -m unittest tests.test_calendar tests.test_reservations -v` | N/A — unittest covers SQLite/CSRF flows | Revert `app/{admin,reservations}.py`, `templates/{admin_calendar,booking}.html`, `tests/test_{calendar,reservations}.py`; restore DB |
| 4 | S3 promotions/comments | PR 4 | `python3 -m unittest tests.test_promotions tests.test_comments -v` | N/A — unittest covers expiry/moderation | Revert `app/{promotions,comments}.py`, `templates/{promotions,guestbook}.html`, `tests/test_{promotions,comments}.py`; restore DB |

## Phase 1: S1a — foundation/auth/Range

- [x] 1.1 RED `tests/test_range.py`: `206` bytes/headers, `416`, escaped ID denied without path disclosure.
- [x] 1.2 RED `tests/test_auth.py`: wrong password/off-LAN/POST w/o CSRF rejected, valid token accepted.
- [x] 1.3 `app/config.py`, `config.yaml`: LAN bind, video/media roots, WhatsApp number, DB path; no TLS.
- [x] 1.4 `app/db.py`: WAL schema, FKs, CHECKs, `date_locks.date PK`; timestamped DB backup.
- [x] 1.5 `app/media.py`: opaque IDs, `realpath` containment, 64 KiB Range, 206/416/200, `nosniff`.
- [x] 1.6 `app/auth.py`: PBKDF2, session cookie, `compare_digest` CSRF, `is_private` peer guard.
- [x] 1.7 `app/__init__.py` factory, `requirements.txt` pins, `deploy/*.service`, init git.
- [x] 1.8 `tests/test_schema.py`: constraints, backup/restore, bad file hidden.

## Phase 2: S1b — public reads

- [x] 2.1 `app/public.py`: `/`, `/watch/<id>` player plus `/v/<id>` stream kept in `app/media.py`; `visible`/`fast_start`/`published` filters; empty state.
- [x] 2.2 `templates/{base,catalog,calendar,player}.html`: Mexican Spanish copy, auto-escape, poster fallback.
- [x] 2.3 `static/`: vanilla JS `wa.me` prefill, canvas poster, CSS.
- [x] 2.4 `tests/test_public.py`: empty catalog, hidden bad file, hidden draft, Spanish labels.

## Phase 3: S2 — calendar/reservations

- [ ] 3.1 RED `tests/test_{calendar,reservations}.py`: publish/draft, prefill/no email, approve→BLOCK, rebook barred, unblock.
- [ ] 3.2 `app/admin.py`: login-gated event CRUD, CSRF on every POST.
- [ ] 3.3 `app/reservations.py`: pending rows, `wa.me` prefill, transactional lock+confirm, cancel/unblock.
- [ ] 3.4 `templates/{admin_calendar,booking}.html`: CRUD/booking forms, Spanish copy.

## Phase 4: S3 — promotions/comments

- [ ] 4.1 RED `tests/test_{promotions,comments}.py`: expiry, pending/approved/rejected visibility, CSRF reject.
- [ ] 4.2 `app/promotions.py`: CRUD, validity window, optional `data/media/` image, sort order.
- [ ] 4.3 `app/comments.py`: pending insert, approve/reject, approved-only public reads.
- [ ] 4.4 `templates/{promotions,guestbook}.html`: public/admin views, Spanish copy.

## Phase 5: Verification

- [ ] 5.1 `python3 -m unittest discover -s tests && bash tests/smoke_range.sh`; no TLS/email/transcode/path disclosure.
