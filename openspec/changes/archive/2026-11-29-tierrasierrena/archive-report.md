# Archive Report: tierrasierrena

**Change**: tierrasierrena
**Archived on**: 2026-11-29
**Artifact store**: hybrid (OpenSpec filesystem + Engram)
**Archive path**: `openspec/changes/archive/2026-11-29-tierrasierrena/`
**Engram topic**: `sdd/tierrasierrena/archive-report`
**Final verdict at close**: PASS WITH WARNINGS (0 CRITICAL findings)

## Final State at Close

This report describes the change at close, not at the time the intermediate snapshots were written. The orchestrator re-verified the final state immediately before the archive launch.

| Fact | Final value | Authority |
|---|---|---|
| Tasks | 21/21 complete, including 5.1 | Persisted `tasks.md` (archive folder) |
| Verification verdict | PASS WITH WARNINGS, 0 blockers, 0 CRITICAL | `verify-report.md` #179 + orchestrator final-state facts |
| Requirements / scenarios | 11/11 requirements, 25/25 scenarios covered | #179, corroborated by canonical spec counts |
| Tests | 44 passed / 0 failed / 0 skipped; `tests/smoke_range.sh` PASS | #179 + orchestrator re-verification |
| Static build check | `.venv/bin/python -m compileall -q app` exit 0 | #179 |
| Delivery | Stacked commits on `main`; no git remote, so no PR was created | Launch prompt + git log |

### Commit lineage

| Commit | Scope |
|---|---|
| `d36a3b9` | SDD planning artifacts base |
| `07dc9d2` | S1a-1 foundation/auth/Range (371 authored lines) |
| `7d38324` | S1a-2 Range containment and tests (326 authored lines) |
| `29a98ae` | S1b public catalog/calendar/player (397 authored lines) |
| `ccc55e2` | S2 calendar admin and reservations (394 authored lines) |
| `dd1e391` | S3 promotions and guestbook (398 authored lines) |
| `73b9edc` | Closed task 5.1 and added the verification report |
| Archive commit | Created after this report was written; see git history for the archive move hash |

All implementation slices stayed under the 400-line review budget. No code changes were made during archive.

## Gates Applied

- **Task Completion Gate**: passed. The persisted tasks artifact has 21 `[x]` entries and zero `- [ ]` entries. Engram `sdd/tierrasierrena/tasks` #171 is an intermediate snapshot that still shows 5.1 unchecked; the persisted artifact is the authoritative source for completion, so no stale-checkbox reconciliation was needed.
- **Native Review Receipt Gate**: `reviewGate` is structurally absent; no review transaction, ledger, receipt, or gate-context artifact exists for this change. Archive proceeded under ordinary repository policy.
- **CRITICAL gate**: passed. `verify-report` #179 records 0 CRITICAL findings and 0 blockers.
- **Action Context Guard**: no `workspace-planning` mode and no `allowedEditRoots` restriction were supplied; all operations stayed inside the repository root.

## Verification Evidence

Commands declared in `openspec/config.yaml` and confirmed in #179:

```text
$ .venv/bin/python -m unittest discover -s tests && bash tests/smoke_range.sh
Ran 44 tests in 2.503s
OK
PASS: 206 exact bytes/headers, 416, 200, and opaque-ID denial (smoke_range.sh)
exit=0

$ .venv/bin/python -m compileall -q app
exit=0; output empty
```

The machine-readable header of #179 records `verdict: pass`, `blockers: 0`, `critical_findings: 0`, `requirements: 11/11`, `scenarios: 25/25`; the prose verdict is PASS WITH WARNINGS because two non-blocking warnings and two suggestions are recorded. These are complementary representations, not a contradiction.

Native SDD tooling is unavailable in gentle-ai 4.3.1 (`sdd-verify-validate` returns `unknown command`). The user approved artifact-based tracking; no native attestation or fabricated token is implied.

## Spec Sync

No delta-spec directory existed in the change folder. `sdd-spec` wrote the six new capabilities directly to canonical specs, and Engram discovery #167 records that the orchestrator resolved the earlier path conflict in favor of `openspec/specs/`. Therefore this archive performed **no** requirement additions, modifications, removals, or renames. The six canonical specs were left byte-identical; their SHA-256 hashes were captured before and after the archive move and match exactly.

| Domain | Main spec | Action at archive | Requirements / scenarios |
|---|---|---|---|
| admin-access | `openspec/specs/admin-access/spec.md` | No-op, already canonical | 2 / 5 |
| comments | `openspec/specs/comments/spec.md` | No-op, already canonical | 1 / 3 |
| event-calendar | `openspec/specs/event-calendar/spec.md` | No-op, already canonical | 2 / 3 |
| promotions | `openspec/specs/promotions/spec.md` | No-op, already canonical | 2 / 4 |
| reservations | `openspec/specs/reservations/spec.md` | No-op, already canonical | 2 / 5 |
| video-library | `openspec/specs/video-library/spec.md` | No-op, already canonical | 2 / 5 |

No destructive delta was present, so no destructive merge and no confirmation for one were needed.

Canonical SHA-256 values, unchanged before and after the move:

```text
e93750e94464c4214cbe45e4e9ce613c9395a114ab8b5394d5024aa17214abd0  admin-access/spec.md
a21af11080ee3d6534bd5eb41456d92ea3941196464891c95785c4ada25fec3e  comments/spec.md
01fb8c45464dfafd21c828b663ee9e36dc5f53f2e8f441fab14015649170b9e1  event-calendar/spec.md
619bf58f9ae1aef0bc0c4141bd57d6f00862107d27d6cdf9889cd0387261835d  promotions/spec.md
0bdb6b1203c44fe446f46101bfc69b6d52a5d84f91b032f1a71408d285e2db5b  reservations/spec.md
fa3423c49e725099d04c26fec4372b31db3ae9dadeaa5516a5f4dbabb568400e  video-library/spec.md
```

## Mechanical Archive Readback

The change folder was copied to a temporary snapshot, moved with `git mv`, and compared recursively against the snapshot. Verbatim readback:

```text
BEGIN diff -r output

END diff -r output (exit=0, bytes=0)
```

Empty output with exit 0 is the only passing evidence. The source folder `openspec/changes/tierrasierrena/` no longer exists.

## Archive Contents

- `proposal.md` — present
- `exploration.md` — present
- `design.md` — present
- `tasks.md` — present, 21/21 complete
- `verify-report.md` — present
- `archive-report.md` — this additive report, written after the byte-identity check

## Accepted Warning and Follow-up

The user explicitly chose to archive with the D4 warning. Design D4 states a 40 GiB total / 2 GiB per-file ingest budget enforced at registration and a fast-start media probe. Neither is implemented in `app/db.py:register_video()`: it trusts a caller-supplied `fast_start` flag and derives `visible` from it; the only `st_size` use is in `app/media.py` for streaming. Spec scenarios still pass because non-conforming rows are hidden from public reads.

**Follow-up (not a blocker, no code changed here)**: add validation in `register_video()` for file size, cumulative library budget, and an actual fast-start probe before trusting `fast_start`; add tests for oversized and non-fast-start inputs. Until then, curators must verify MP4/H.264 fast-start compatibility manually before registering a video.

The second warning in #179 (no native verify validator) is a tooling gap, already handled by the approved artifact-based tracking. Suggestion 2 (no-mail assertion is static only) remains a non-blocking improvement if a mail layer is ever introduced.

## Deploy Notes

- `config.yaml` still holds placeholders: `BIND_HOST: 192.168.1.50` and `WHATSAPP_NUMBER: 5210000000000`. Set the real LAN IP and the real WhatsApp number at deploy time.
- Plain HTTP is intentional; there is no TLS by design. Do not expose the service outside the LAN.
- No videos exist yet; the catalog renders a clean Spanish empty state. Add curated fast-start MP4/H.264 files only after the D4 follow-up or with manual validation.
- Deploy uses the systemd unit in `deploy/`, the pinned venv from `requirements.txt`, and timestamped DB backups before any schema change.

## Rollback Guidance

- No destructive migrations were made; data additions are additive. Before any data-affecting change, copy `data/tierrasierrena.db` to a timestamped file under `data/backups/` as `app/db.py:backup_db()` does, and restore that copy plus a service restart if needed.
- Code rollback is slice-scoped on `main`: revert `dd1e391` for S3, `ccc55e2` for S2, `29a98ae` for S1b, and `7d38324`/`07dc9d2` for S1a, in reverse order. Reverting `73b9edc` removes the verification report and reopens task 5.1; do not do that without re-running verification.
- To undo only the archive, move the folder back from `openspec/changes/archive/2026-11-29-tierrasierrena/` to `openspec/changes/tierrasierrena/`. Canonical specs need no restoration because they were not modified.
- There is no git remote, so rollback is local; no PR exists to close.

## Lineage

| Observation | Artifact |
|---|---|
| #162 | `sdd/tierrasierrena/explore` |
| #164 | `sdd/tierrasierrena/proposal` |
| #166 | `sdd/tierrasierrena/spec` |
| #167 | Discovery: canonical spec path conflict resolution |
| #168 | Discovery: Engram rejects unregistered session ids |
| #169 | `sdd/tierrasierrena/design` |
| #171 | `sdd/tierrasierrena/tasks` (intermediate snapshot) |
| #175 | `sdd/tierrasierrena/apply-progress` (intermediate snapshot) |
| #179 | `sdd/tierrasierrena/verify-report` |
| #180 | `sdd/tierrasierrena/verify-discoveries` |

Filesystem sources read: `openspec/config.yaml`, `openspec/changes/tierrasierrena/tasks.md`, `openspec/changes/tierrasierrena/verify-report.md`, and the six canonical specs in `openspec/specs/`.

## Cycle Closure

The change was planned, specified, designed, implemented, verified, and archived. The SDD cycle is complete with one accepted non-blocking follow-up recorded above.
