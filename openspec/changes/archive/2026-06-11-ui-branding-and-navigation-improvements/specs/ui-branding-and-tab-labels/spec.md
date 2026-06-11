## ADDED Requirements

### Requirement: App header displays "Migration Tool"
The main dashboard page (`/`) header SHALL display the text "Migration Tool" instead of "tableau-migrate".

#### Scenario: Dashboard header shows new name
- **WHEN** the user navigates to `/`
- **THEN** the page header reads "Migration Tool"

### Requirement: Dashboard run cards display workbook name
Each run card on the dashboard SHALL display the `workbook_name` as the primary title. The run ID SHALL be shown as a smaller secondary label beneath the workbook name. If `workbook_name` is null or absent, the run ID SHALL be used as the primary title (fallback behavior).

#### Scenario: Card with workbook name
- **WHEN** a run summary has `workbook_name: "Sales Dashboard"`
- **THEN** the card's primary title is "Sales Dashboard" and the run ID is shown below it in a smaller, muted style

#### Scenario: Card without workbook name falls back to run ID
- **WHEN** a run summary has `workbook_name: null`
- **THEN** the card's primary title is the run ID

### Requirement: Monitor page header displays workbook name
The migration monitor page (`/migrate/[id]`) header SHALL display the workbook name as the primary `<h1>` title and the run ID as a secondary subtitle. If the workbook name is unavailable, the run ID SHALL be used as the primary title.

#### Scenario: Monitor header shows workbook name
- **WHEN** the run summary for `id` includes `workbook_name: "HR Attrition Analysis"`
- **THEN** the monitor page header `<h1>` reads "HR Attrition Analysis" with the run ID displayed smaller below

#### Scenario: Monitor header fallback to run ID
- **WHEN** the run summary has no `workbook_name`
- **THEN** the monitor page `<h1>` displays the run ID as before

### Requirement: Explorer page header displays workbook name
The explorer page (`/explore/[id]`) header SHALL display the workbook name as the primary `<h1>` and the run ID as a smaller subtitle. Same fallback as the monitor page.

#### Scenario: Explorer header shows workbook name
- **WHEN** the model or run summary for `id` has a workbook name
- **THEN** the explorer page `<h1>` reads the workbook name with the run ID as subtitle

### Requirement: Explorer tabs use new order and labels
The Explorer page tabs SHALL appear in this order: **Fields**, **Graph**, **LookML**, **Debugging**, **Mapping**, **Reasoning**. The default active tab SHALL be **Fields**. The tab previously labelled "Reports" SHALL be labelled "Debugging". The tab previously labelled "Diff" SHALL be labelled "Mapping".

#### Scenario: Fields tab is the default
- **WHEN** the user navigates to `/explore/[id]`
- **THEN** the "Fields" tab is active by default

#### Scenario: Debugging tab replaces Reports
- **WHEN** the explorer tabs are rendered
- **THEN** no tab labelled "Reports" exists; a tab labelled "Debugging" shows the reports content

#### Scenario: Mapping tab replaces Diff
- **WHEN** the explorer tabs are rendered
- **THEN** no tab labelled "Diff" exists; a tab labelled "Mapping" shows the diff/mapping content

#### Scenario: Tab order is correct
- **WHEN** the explorer tabs are rendered
- **THEN** tabs appear in order: Fields, Graph, LookML, Debugging, Mapping, Reasoning
