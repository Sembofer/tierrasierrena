# Event Calendar Specification

## Purpose
Admin-authored dated events with a public read-only view.

## Requirements

### Requirement: Admin-authored events
The system MUST let an admin create, update and publish dated events, and MUST expose only published events to the public.

#### Scenario: Publish an event
- GIVEN an admin-authored event with a date
- WHEN the admin publishes it
- THEN the event appears on the public calendar on that date

#### Scenario: Unpublished event
- GIVEN an event in draft state
- WHEN a visitor views the calendar
- THEN the event is not shown

### Requirement: Public presentation language
All public pages across capabilities MUST present copy in Mexican Spanish.

#### Scenario: Public rendering
- GIVEN a visitor on any public page
- WHEN the page renders
- THEN its visible labels and messages are in Mexican Spanish

## Rollback
Events are stored records; restore the timestamped DB backup, revert code and restart.
