# Reservations Specification

## Purpose
Client booking requests prepared for WhatsApp, approved by an admin, with hard date blocking.

## Requirements

### Requirement: WhatsApp prefill without email
The system MUST let a client compose a booking request prefilled for WhatsApp and MUST NOT send automated email.

#### Scenario: Prefilled request
- GIVEN a client has selected a desired date
- WHEN the client chooses to request a reservation
- THEN a WhatsApp message containing the request details is prepared

#### Scenario: No email
- GIVEN a submitted reservation request
- WHEN it is stored
- THEN no automated email is sent to the client or admin

### Requirement: Approval blocks the date
An admin approval MUST mark the requested date as BLOCKED and MUST prevent a second booking on it. An admin MUST be able to unblock the date when the client cancels.

#### Scenario: Approval
- GIVEN a pending reservation request
- WHEN the admin approves it
- THEN the requested date becomes BLOCKED on the calendar

#### Scenario: Double booking
- GIVEN a date already BLOCKED
- WHEN another client requests that date
- THEN the request cannot be confirmed for that date

#### Scenario: Cancellation
- GIVEN a BLOCKED date whose client cancelled
- WHEN the admin unblocks it
- THEN the date is available again

## Rollback
Reservations and date blocks are stored records; restore the timestamped DB backup, revert code and restart.
