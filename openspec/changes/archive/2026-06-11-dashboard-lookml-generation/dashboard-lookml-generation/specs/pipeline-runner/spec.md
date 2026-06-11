## ADDED Requirements

### Requirement: Output directory includes _working subdirectory for intermediate artifacts

The pipeline output directory structure SHALL include a `_working/` subdirectory for intermediate artifacts that are not part of the final Looker import.

#### Scenario: _working/dashboards_baseline/ present when dashboards exist
- **WHEN** `run_pipeline()` completes for a workbook with dashboards
- **THEN** `output_dir/_working/dashboards_baseline/` exists and contains one `.dashboard.lkml` file per dashboard

#### Scenario: _working/ not present when no dashboards
- **WHEN** `run_pipeline()` completes for a workbook with no dashboards
- **THEN** no `_working/` directory exists in the output

### Requirement: build_result includes dashboard artifacts in lkml_artifacts

The `build_result()` function SHALL include `.dashboard.lkml` files from `generated_artifacts` in the `lkml_artifacts` dict passed to `write_run_artifacts`.

#### Scenario: Dashboard files appear in lkml_artifacts
- **WHEN** `build_result()` processes a final state containing dashboard artifacts
- **THEN** the returned `MigrationRunResult.lkml_artifacts` contains entries for each `.dashboard.lkml` file

### Requirement: Migration report counts dashboard artifacts

The migration report SHALL include dashboard file counts alongside view and model counts.

#### Scenario: Report includes dashboard count
- **WHEN** a migration produces 3 dashboard files
- **THEN** the migration report includes a line indicating 3 dashboards were generated
