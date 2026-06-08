## ADDED Requirements

### Requirement: Dashboard page lists migration runs
The dashboard page at `/` SHALL display a list of all migration runs with their status, field count, and creation time.

#### Scenario: Display completed runs
- **GIVEN** the API returns two runs: one completed with 47 fields, one running
- **WHEN** the user navigates to `/`
- **THEN** the page displays a card for each run showing its name, status badge (complete/running/paused), field count, and relative timestamp

#### Scenario: Empty state
- **GIVEN** the API returns an empty array of runs
- **WHEN** the user navigates to `/`
- **THEN** the page displays an empty state message with a prompt to start a new migration

### Requirement: Upload workbook to start migration
The dashboard SHALL provide a file upload form that accepts `.twb` or `.twbx` files and starts a new migration run.

#### Scenario: Upload a .twb file
- **GIVEN** the user is on the dashboard page
- **WHEN** the user selects a `.twb` file and clicks "Start Migration"
- **THEN** the file is uploaded via `POST /api/migrations`, and the user is redirected to `/migrate/{id}` for the new run

#### Scenario: Reject non-Tableau files
- **GIVEN** the user is on the dashboard page
- **WHEN** the user selects a `.csv` file
- **THEN** the upload button is disabled and a validation message indicates only `.twb`/`.twbx` files are accepted

### Requirement: Configure migration settings
The upload form SHALL allow configuring migration mode and target before starting a run.

#### Scenario: Select assisted mode
- **GIVEN** the user is on the dashboard page
- **WHEN** the user selects "Assisted" mode and clicks "Start Migration"
- **THEN** the migration is started with `mode: "assisted"` in the config payload

#### Scenario: Default settings
- **GIVEN** the user is on the dashboard page and has not changed any settings
- **WHEN** the user uploads a file and clicks "Start Migration"
- **THEN** the migration is started with `mode: "auto"` and `target: "lookml"`

### Requirement: Navigate to run detail
Each run card in the list SHALL link to the appropriate detail page.

#### Scenario: Click a completed run
- **GIVEN** a completed run `run-abc` is displayed in the list
- **WHEN** the user clicks the run card
- **THEN** the browser navigates to `/explore/run-abc`

#### Scenario: Click a running migration
- **GIVEN** a running run `run-def` is displayed in the list
- **WHEN** the user clicks the run card
- **THEN** the browser navigates to `/migrate/run-def`
