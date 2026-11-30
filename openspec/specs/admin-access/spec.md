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

## Rollback
Admin credentials and sessions are stored state; restore the timestamped DB backup, revert code and restart.
