# Proposal: tierrasierrena public site

## Intent
Greenfield Raspberry Pi site for a Mexican corridos band: local videos, calendar with reservations, admin promotions, moderated guestbook. Public copy Spanish; artifacts English. Confirmed: WhatsApp-prefilled bookings, admin approves → date BLOCKED, admin unblocks on cancel, no email; one shared password, LAN-only, no TLS; no videos yet, curated empty catalog, MP4/H.264 fast-start, no transcoding; promotions with image/validity, auto-hidden on expiry; guestbook public after approval.

## Scope
### In Scope
- Public catalog, calendar, promotions, reservations, guestbook.
- ID-addressed Range streaming; catalog + curation.
- SQLite; one-password LAN admin with CSRF.
- Admin: calendar/promotions CRUD, block/unblock, moderation.
- Timestamped DB backups before schema changes.

### Out of Scope
Transcoding, HTTPS, internet, email, multi-user auth, captcha, imports, Docker; disk budget (design).

## Capabilities
> `openspec/specs/` empty; all new.

### New Capabilities
- `video-library`: catalog, ID Range streaming, ingest contract.
- `event-calendar`: admin-authored dated events.
- `reservations`: WhatsApp prefill, approve blocks, unblock.
- `promotions`: text/image/validity, auto-hide, CRUD.
- `comments`: guestbook, public after approval.
- `admin-access`: one password, LAN-only, CSRF.

### Modified Capabilities
None.

## Approach
Python + SQLite; videos streamed from registry outside static routes; stack fixed in design. Chunked streaming, opaque IDs with `realpath` containment, `206` + Range headers.

## Affected Areas
| Area | Impact |
|------|--------|
| `openspec/changes/tierrasierrena/proposal.md` | New |
| `openspec/specs/<capability>/spec.md` | New (6) |
| App root (design-fixed) | New |
| `data/tierrasierrena.db` + backups | New |
| `data/videos/`, `data/media/` | New, non-static |

## Slice Boundary
Over 400 lines (`ask-on-risk`); decision before apply:
1. S1 Foundation + public read: schema, auth, Range video, public calendar (Range/path/auth risk).
2. S2 Calendar writes + reservations: CRUD, WhatsApp prefill, approve→BLOCK, unblock.
3. S3 Promotions + comments: auto-hide, approval gate.
Split S1 if needed.

## Risks
- Non-playable video (M): enforce ingest contract; admin flags.
- Range breaks seeking (M): `curl` assertions.
- Traversal (L): ID + `realpath`; no listing.
- No TLS / single disk (M): LAN bind; DB copies.
- No runner/git (M): stdlib tests; init git S1.
- Scope >400 (H): chained slices; decision.

## Rollback Plan
Before schema changes, copy DB to timestamped file; restore DB, revert code, restart. Ingest/images additive; no deletion, no destructive migrations. Init git at S1.

## Dependencies
Python 3.13.5 + SQLite aarch64; playable MP4/H.264; LAN admin; disk budget in design.

## Success Criteria
- [ ] Public pages in Mexican Spanish.
- [ ] Seeks return `206`; no fallback.
- [ ] No path escapes video root.
- [ ] Approval blocks; unblock restores.
- [ ] Expired promos hidden; approved comments only.
- [ ] Admin LAN-only, one password, CSRF.
- [ ] Slices pass tests within 400 lines.
