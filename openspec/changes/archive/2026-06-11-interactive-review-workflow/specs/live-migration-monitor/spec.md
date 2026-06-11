## MODIFIED Requirements

### Requirement: Pipeline progress visualization
The live monitor page at `/migrate/{id}` SHALL display a horizontal pipeline progress bar showing all phases with their current status.

#### Scenario: Display phase progression
- **GIVEN** a WebSocket connection to `/ws/migrate/{id}` streams `{ phase: "analyze", status: "running" }`
- **WHEN** the event is received
- **THEN** the progress bar shows "ingest" as completed (green check), "analyze" as in-progress (spinner), and remaining phases as pending (grey circle)

#### Scenario: Phase completes
- **GIVEN** the monitor is showing "analyze" as in-progress
- **WHEN** a WebSocket event `{ phase: "analyze", status: "complete" }` is received
- **THEN** the "analyze" phase transitions to completed and "decide" transitions to in-progress

#### Scenario: Migration completes with flagged fields
- **GIVEN** an active WebSocket connection
- **WHEN** a `{ phase: "validate", status: "complete", final: true, review_summary: { needs_review: 6, ... } }` event is received
- **THEN** the monitor shows a completion banner with a review summary (e.g., "6 fields need review") and an "Enter Review Mode" link to `/migrate/{id}/review` alongside the existing "View Results" link

#### Scenario: Migration completes with no flagged fields
- **GIVEN** an active WebSocket connection
- **WHEN** a `{ phase: "validate", status: "complete", final: true, review_summary: { needs_review: 0 } }` event is received
- **THEN** the monitor shows the existing "Migration complete" banner with a "View Results" link and no review mode entry point
