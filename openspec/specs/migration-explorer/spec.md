## ADDED Requirements

### Requirement: Tabbed explorer layout
The explorer page at `/explore/{id}` SHALL display a tabbed interface with tabs for Graph, Fields, LookML, Reports, Reasoning, and Diff.

#### Scenario: Navigate between tabs
- **GIVEN** the user is on the explorer page for run `run-abc`
- **WHEN** the user clicks the "Fields" tab
- **THEN** the fields panel is displayed and the "Fields" tab is visually active

#### Scenario: Default tab
- **GIVEN** the user navigates to `/explore/{id}`
- **WHEN** the page loads
- **THEN** the "Graph" tab is active by default

### Requirement: Field browser table
The Fields tab SHALL display a sortable, filterable table of all fields from the enriched semantic model.

#### Scenario: Display fields with metadata
- **GIVEN** the enriched model contains 3 views with a total of 20 fields
- **WHEN** the Fields tab is active
- **THEN** a table is displayed with columns: Name, Original Name, LookML Type, Datatype, Confidence, Migration Risk, Needs Review

#### Scenario: Sort by confidence
- **GIVEN** the field table is displayed
- **WHEN** the user clicks the "Confidence" column header
- **THEN** the table rows are sorted by confidence score in ascending order (lowest first)

#### Scenario: Filter by LookML type
- **GIVEN** the field table is displayed with fields of types dimension, measure, and unsupported
- **WHEN** the user selects "unsupported" from the type filter
- **THEN** only fields with `lookml_type: "unsupported"` are shown

#### Scenario: Filter by needs review
- **GIVEN** the field table is displayed
- **WHEN** the user toggles "Needs Review Only"
- **THEN** only fields with `needs_human_review: true` are shown

### Requirement: Field detail and inline edit
Clicking a row in the field table SHALL expand a detail view with all field metadata and allow editing the classification.

#### Scenario: Expand field detail
- **GIVEN** the field table is displayed
- **WHEN** the user clicks the row for field `profit_ratio`
- **THEN** an expanded detail section shows: formula, SQL, description, reasoning, confidence, and all metadata fields

#### Scenario: Edit classification from table
- **GIVEN** the detail view is expanded for `profit_ratio`
- **WHEN** the user changes `lookml_type` to "dimension" and clicks "Save"
- **THEN** a `PUT /api/migrations/{id}/fields/profit_ratio` request updates the file and the table row reflects the new type

### Requirement: LookML code preview
The LookML tab SHALL display syntax-highlighted LookML files with a file selector.

#### Scenario: View a LookML view file
- **GIVEN** the run produced `lookml/views/orders.view.lkml` and `lookml/models/migrated.model.lkml`
- **WHEN** the LookML tab is active
- **THEN** a file list sidebar shows all LookML files and the first file is displayed with syntax highlighting in the main panel

#### Scenario: Switch between files
- **GIVEN** the LookML tab shows `orders.view.lkml`
- **WHEN** the user clicks `migrated.model.lkml` in the sidebar
- **THEN** the main panel switches to display the model file content

### Requirement: Reports viewer
The Reports tab SHALL display all markdown reports rendered as HTML.

#### Scenario: View decision log
- **GIVEN** the run produced `reports/decision_log.md`
- **WHEN** the user selects "Decision Log" in the reports tab
- **THEN** the markdown content is rendered as formatted HTML

#### Scenario: View field mapping CSV
- **GIVEN** the run produced `reports/field_mapping.csv`
- **WHEN** the user selects "Field Mapping" in the reports tab
- **THEN** the CSV is rendered as a formatted table

### Requirement: Reasoning inspector
The Reasoning tab SHALL display the reasoning log with per-field drill-down.

#### Scenario: List reasoning records
- **GIVEN** the run produced a reasoning log with 15 entries
- **WHEN** the Reasoning tab is active
- **THEN** a list of reasoning records is displayed showing field name, confidence, and a reasoning summary

#### Scenario: Expand reasoning detail
- **GIVEN** the reasoning list is displayed
- **WHEN** the user clicks a reasoning record for `profit_ratio`
- **THEN** the full reasoning chain is shown: reasoning text, alternatives considered, confidence score, and token usage

### Requirement: Before/after diff view
The Diff tab at `/explore/{id}/diff` SHALL display a side-by-side comparison of Tableau source structure and generated LookML output.

#### Scenario: Display diff for a datasource
- **GIVEN** a run that migrated datasource "Orders" with 10 fields to a LookML view
- **WHEN** the Diff tab is active and "Orders" is selected
- **THEN** the left panel shows the Tableau source structure (field names, types, formulas) and the right panel shows the corresponding LookML view code

#### Scenario: Highlight mapped fields
- **GIVEN** the diff view is displayed
- **WHEN** the user hovers over a Tableau field in the left panel
- **THEN** the corresponding LookML dimension/measure in the right panel is highlighted
