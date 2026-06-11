## ADDED Requirements

### Requirement: Review page accessible after pipeline completion

The system SHALL provide a review page at `/migrate/{id}/review` that is navigable from the migration monitor when flagged fields exist.

#### Scenario: Review page loads field list
- **GIVEN** a completed migration run with id `run-abc`
- **WHEN** the user navigates to `/migrate/run-abc/review`
- **THEN** the page loads and displays a sidebar listing all fields that need review, sorted by confidence ascending

### Requirement: Field sidebar with review status

The review page SHALL display a sidebar listing fields needing review with their current review status (pending or done).

#### Scenario: Sidebar shows pending fields
- **GIVEN** 6 fields need review and none have been accepted
- **WHEN** the review page loads
- **THEN** the sidebar lists all 6 fields with status "pending", showing field name and confidence

#### Scenario: Sidebar updates on field acceptance
- **GIVEN** the user accepts field `profit_ratio`
- **WHEN** the acceptance is confirmed
- **THEN** the sidebar marks `profit_ratio` as "done" with a checkmark and the remaining count decreases by one

#### Scenario: Clicking a sidebar field loads its detail panel
- **GIVEN** the sidebar lists fields `profit_ratio` and `ytd_sales`
- **WHEN** the user clicks `ytd_sales`
- **THEN** the detail panel shows field context and the LookML editor for `ytd_sales`

### Requirement: Field context display

The detail panel SHALL display the selected field's original Tableau context alongside the editor.

#### Scenario: Field context shows formula and classification
- **GIVEN** field `profit_ratio` is selected
- **WHEN** the context panel renders
- **THEN** it displays the field's original name, Tableau formula, auto-generated SQL, confidence score, migration risk, and reasoning

### Requirement: LookML editor for manual editing

The detail panel SHALL include a syntax-highlighted code editor for viewing and editing the auto-generated LookML for a field.

#### Scenario: Editor is pre-populated with auto-generated LookML
- **GIVEN** the user selects a field that has auto-generated LookML
- **WHEN** the editor loads
- **THEN** it is pre-populated with the auto-generated LookML for that field

#### Scenario: User edits LookML freely
- **GIVEN** the editor is populated with LookML
- **WHEN** the user types changes
- **THEN** the editor content updates and is available for acceptance

#### Scenario: Editor has LookML syntax highlighting
- **GIVEN** the editor is rendered
- **WHEN** LookML keywords (`dimension`, `measure`, `sql`, `type`) are present
- **THEN** they are visually highlighted

### Requirement: Accept and skip actions

The review page SHALL allow the user to accept a field's edited LookML or skip it.

#### Scenario: Accept field saves override
- **GIVEN** the editor contains edited LookML for field `profit_ratio`
- **WHEN** the user clicks "Accept"
- **THEN** the accepted LookML is sent to the backend and stored as a field override

#### Scenario: Skip field keeps auto-generated LookML
- **GIVEN** the user is viewing field `ytd_sales`
- **WHEN** the user clicks "Skip" or navigates to another field without accepting
- **THEN** no override is recorded and the auto-generated LookML remains for that field

### Requirement: Apply overrides after review

The review page SHALL offer an "Apply Overrides" action that patches the generated `.lkml` files.

#### Scenario: Apply overrides patches LookML files
- **GIVEN** the user has accepted overrides for 4 of 6 flagged fields
- **WHEN** the user clicks "Apply Overrides"
- **THEN** the backend patches the generated `.lkml` files with the accepted LookML
- **AND** a success banner is shown with a link to `/explore/{id}`

#### Scenario: Apply with no overrides is a no-op
- **GIVEN** the user has not accepted any overrides
- **WHEN** the user clicks "Apply Overrides"
- **THEN** no `.lkml` files are modified and the response returns `patched_files: []`

### Requirement: Overridden fields flagged on explore page

The explore page field table SHALL display a visual indicator on rows where a field override has been accepted.

#### Scenario: Edited badge on overridden row
- **GIVEN** the user has accepted an override for field `avg_deal_size`
- **WHEN** the user navigates to the explore page fields tab
- **THEN** the `avg_deal_size` row shows a blue "✎ Edited" badge alongside the "Review" badge
