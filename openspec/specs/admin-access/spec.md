# Admin Access Specification

## Purpose
Single-password, LAN-only administration with CSRF protection on state changes.

## Requirements

### Requirement: Single shared password on LAN only
The system MUST grant admin access with one shared password and MUST restrict the admin surface to the LAN. It MUST NOT offer HTTPS, internet exposure or multi-user accounts in this change.

#### Scenario: Correct password
- GIVEN a user on the LAN
- WHEN the shared password is correct
- THEN admin access is granted

#### Scenario: Wrong password
- GIVEN a user on the LAN
- WHEN the shared password is incorrect
- THEN admin access is denied

#### Scenario: Off-LAN request
- GIVEN a request originating outside the LAN
- WHEN it targets an admin route
- THEN the connection is refused

### Requirement: CSRF on state changes
The system MUST require a valid CSRF token on every state-changing admin request and MUST reject such requests without one.

#### Scenario: Valid token
- GIVEN an admin session with a valid CSRF token
- WHEN an admin submits a state-changing form
- THEN the change is applied

#### Scenario: Missing or invalid token
- GIVEN an admin request without a valid CSRF token
- WHEN it attempts a state change
- THEN the change is rejected

### Requirement: Protected admin video routes

Every new upload, listing, publish, delete, and replace route MUST sit behind the LAN gate and an authenticated admin session. Multipart forms MUST carry a hidden CSRF token; header-only tokens MUST NOT be accepted. Off-LAN requests MUST return 403, anonymous requests MUST redirect to login, and missing or invalid CSRF tokens MUST return 400 (or 401 when no session exists).

#### Scenario: test_video_admin_routes_require_lan_and_login
- GIVEN an off-LAN request to any new video admin route
- WHEN it is dispatched
- THEN the response is 403 and no admin action is performed

#### Scenario: test_anonymous_video_admin_redirects_to_login
- GIVEN an unauthenticated on-LAN admin request
- WHEN a video admin route is requested
- THEN the response redirects to the login page

#### Scenario: test_upload_csrf_hidden_form_field_required
- GIVEN an authenticated admin posting multipart upload without the hidden `csrf_token` field
- WHEN the request is submitted
- THEN it is rejected with 400 and nothing is ingested

#### Scenario: test_header_only_csrf_token_is_ignored
- GIVEN a valid token sent only in a header
- WHEN the upload POST is submitted
- THEN it is rejected because the form field is missing

#### Scenario: test_curation_delete_replace_require_gate_and_csrf
- GIVEN authenticated on-LAN admin sessions without valid CSRF fields
- WHEN publish, delete, or replace is submitted
- THEN each change is rejected with 400

### Requirement: No new public video admin surface

This change MUST NOT add a public upload or management route, MUST NOT expose a directory listing, and MUST return only reason codes in error responses.

#### Scenario: test_no_public_upload_or_management_route
- GIVEN an anonymous visitor on the LAN
- WHEN upload or management URLs are requested
- THEN no public route serves them and login is required

#### Scenario: test_video_root_has_no_directory_listing
- GIVEN files under `VIDEO_ROOT`
- WHEN a listing URL is requested
- THEN no directory contents are disclosed

#### Scenario: test_error_response_exposes_reason_code_only
- GIVEN a rejected upload or management action
- WHEN the error response is rendered
- THEN it contains a reason code and neutral copy, with no path or stack trace

## Rollback
Admin credentials and sessions are stored state; restore the timestamped DB backup, revert code and restart.
