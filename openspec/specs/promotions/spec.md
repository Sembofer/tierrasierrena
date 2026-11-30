# Promotions Specification

## Purpose
Admin-managed promotional content with text, image and a validity window.

## Requirements

### Requirement: Admin promotion CRUD
The system MUST let an admin create, update and delete promotions that carry text, an optional image and a validity window.

#### Scenario: Create with media
- GIVEN an admin provides text, an image and validity dates
- WHEN the promotion is saved
- THEN it is registered with those values

#### Scenario: Update and delete
- GIVEN an existing promotion
- WHEN the admin edits or deletes it
- THEN the public view reflects the change or removal

### Requirement: Automatic expiry
The system MUST hide a promotion outside its validity window without deleting it, and MUST show it while the window is open.

#### Scenario: Expired promotion
- GIVEN a promotion whose validity window has ended
- WHEN a visitor opens public promotions
- THEN the promotion is not shown

#### Scenario: Active promotion
- GIVEN a promotion inside its validity window
- WHEN a visitor opens public promotions
- THEN its text and image are shown

## Rollback
Promotions and images are additive; restore the timestamped DB backup, revert code and restart.
