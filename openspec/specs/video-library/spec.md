# Video Library Specification

## Purpose
Curated local catalog with safe byte-range playback and no server-side transcoding.

## Requirements

### Requirement: Curated catalog and ingest contract
The system MUST list only curated, visible entries and MUST render an empty catalog cleanly. It MUST accept only fast-start MP4/H.264 files, MUST NOT transcode, and SHOULD flag non-conforming files to the admin.

#### Scenario: Empty catalog
- GIVEN no video is marked visible
- WHEN a visitor opens the catalog
- THEN an empty-state message is shown and no player is offered

#### Scenario: Conforming entry
- GIVEN a fast-start MP4/H.264 file registered under an opaque ID
- WHEN a visitor opens the catalog
- THEN its title and player link are shown

#### Scenario: Non-conforming file
- GIVEN a file that lacks fast-start layout
- WHEN it is registered
- THEN it is flagged for the admin and hidden from the public catalog

### Requirement: ID-addressed Range streaming
The system MUST address files by opaque ID, MUST answer byte ranges with `206 Partial Content` including `Accept-Ranges`, `Content-Range` and `Content-Length`, and MUST verify `realpath` containment within the video root. It MUST NOT expose directory listings or filesystem paths.

#### Scenario: Seek request
- GIVEN a visible video ID
- WHEN the client sends `Range: bytes=100-199`
- THEN the response is `206` with exactly those bytes and correct range headers

#### Scenario: Containment escape
- GIVEN a crafted ID resolving outside the video root
- WHEN it is requested
- THEN access is denied and no path is disclosed

## Rollback
Uploads are additive; restore the timestamped DB backup, revert code and restart.
