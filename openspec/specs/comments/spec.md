# Comments Specification

## Purpose
General guestbook with an admin approval gate before public visibility.

## Requirements

### Requirement: Guestbook submission and moderation gate
The system MUST let a guest submit a general guestbook comment and MUST NOT publish it until an admin approves it. The admin MUST be able to approve or reject pending comments.

#### Scenario: Pending submission
- GIVEN a guest submits a comment
- WHEN it is stored
- THEN it is pending and absent from the public guestbook

#### Scenario: Approval
- GIVEN a pending comment
- WHEN the admin approves it
- THEN it becomes visible in the public guestbook

#### Scenario: Rejection
- GIVEN a pending comment
- WHEN the admin rejects it
- THEN it remains hidden from the public guestbook

## Rollback
Comments are stored records; restore the timestamped DB backup, revert code and restart.
