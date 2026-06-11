## ADDED Requirements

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

### Requirement: Live log stream
The monitor page SHALL display a scrollable log panel that appends log messages received via WebSocket.

#### Scenario: Receive log messages
- **GIVEN** a WebSocket connection is active
- **WHEN** events of type `{ type: "log", message: "Parsed 3 datasources, 47 fields" }` are received
- **THEN** each log message is appended to the log panel with a timestamp

#### Scenario: Auto-scroll behavior
- **GIVEN** the log panel has received 50+ messages and the user has not scrolled up
- **WHEN** a new log message arrives
- **THEN** the panel auto-scrolls to the bottom to show the latest message

#### Scenario: Pause auto-scroll on manual scroll
- **GIVEN** the log panel is auto-scrolling
- **WHEN** the user scrolls up manually
- **THEN** auto-scroll is paused until the user scrolls back to the bottom

### Requirement: Human-in-the-loop decision cards
When the pipeline pauses for human decisions in assisted mode, the monitor SHALL display decision cards with accept/reject actions.

#### Scenario: Display pending decisions
- **GIVEN** a WebSocket event `{ phase: "decide", status: "waiting_human", decisions: [{field: "profit_ratio", suggested: "measure", confidence: 0.62, reasoning: "..."}] }`
- **WHEN** the event is received
- **THEN** the monitor displays a decision card for each pending decision showing the field name, suggested classification, confidence score, and reasoning

#### Scenario: Accept a suggested decision
- **GIVEN** a decision card for field `profit_ratio` is displayed
- **WHEN** the user clicks "Accept"
- **THEN** a `POST /api/migrations/{id}/decisions` request is sent with the accepted classification
- **AND** the decision card is replaced with a confirmed badge

#### Scenario: Override a suggested decision
- **GIVEN** a decision card for field `profit_ratio` suggesting "measure" is displayed
- **WHEN** the user selects "dimension" from a dropdown and clicks "Override"
- **THEN** a `POST /api/migrations/{id}/decisions` request is sent with `lookml_type: "dimension"`
- **AND** the pipeline resumes

### Requirement: WebSocket connection management
The monitor SHALL establish a WebSocket connection on mount and handle disconnection gracefully.

#### Scenario: Connect on page load
- **GIVEN** the user navigates to `/migrate/{id}`
- **WHEN** the page mounts
- **THEN** a WebSocket connection is opened to `ws://localhost:{port}/ws/migrate/{id}`

#### Scenario: Connection lost
- **GIVEN** an active WebSocket connection
- **WHEN** the connection drops
- **THEN** the monitor displays a "Connection lost — reconnecting..." banner and attempts to reconnect with exponential backoff

#### Scenario: Migration completes
- **GIVEN** an active WebSocket connection
- **WHEN** a `{ phase: "validate", status: "complete", final: true }` event is received
- **THEN** the monitor shows a "Migration complete" banner with a link to `/explore/{id}`

#### Scenario: Migration completes with flagged fields
- **GIVEN** an active WebSocket connection
- **WHEN** a `{ phase: "validate", status: "complete", final: true, review_summary: { needs_review: 6, ... } }` event is received
- **THEN** the monitor shows a completion banner with a review summary (e.g., "6 fields need review") and an "Enter Review Mode" link to `/migrate/{id}/review` alongside the existing "View Results" link

#### Scenario: Migration completes with no flagged fields
- **GIVEN** an active WebSocket connection
- **WHEN** a `{ phase: "validate", status: "complete", final: true, review_summary: { needs_review: 0 } }` event is received
- **THEN** the monitor shows the existing "Migration complete" banner with a "View Results" link and no review mode entry point
