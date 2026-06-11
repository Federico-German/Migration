## ADDED Requirements

### Requirement: Run summary includes workbook name
The `GET /api/migrations` endpoint SHALL return an optional `workbook_name` field in each run summary object. The value SHALL be derived by scanning the run's `input/` directory for the first `.twb` or `.twbx` file and returning its filename stem (without extension). If no workbook file is found, the field SHALL be `null`.

#### Scenario: Workbook run returns name
- **WHEN** a run directory contains `input/Sales Dashboard.twbx`
- **THEN** the run summary object includes `"workbook_name": "Sales Dashboard"`

#### Scenario: Datasource-only run returns null
- **WHEN** a run directory's `input/` folder contains only a `.tds` file and no `.twb`/`.twbx`
- **THEN** the run summary object includes `"workbook_name": null`

#### Scenario: Missing input directory returns null
- **WHEN** a run directory has no `input/` subdirectory
- **THEN** the run summary object includes `"workbook_name": null`

#### Scenario: Workbook name available for in-progress runs
- **WHEN** a run has status `"running"` (pipeline not yet complete) and its `input/` contains a `.twbx` file
- **THEN** the run summary still includes the correct `workbook_name`
