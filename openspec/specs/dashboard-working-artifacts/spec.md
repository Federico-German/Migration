## ADDED Requirements

### Requirement: Deterministic dashboard baselines written to working directory

The generate phase SHALL write the deterministic (pre-LLM) dashboard baseline for each dashboard to `_working/dashboards_baseline/<name>.dashboard.lkml` inside the run output directory. These files are intermediate artifacts, not part of the final Looker import.

#### Scenario: Baseline file written before LLM enrichment
- **WHEN** the generate phase processes a dashboard
- **THEN** the deterministic baseline SHALL be written to `_working/dashboards_baseline/<dashboard_name>.dashboard.lkml` before the LLM enrichment loop starts

#### Scenario: Baseline directory created automatically
- **WHEN** the generate phase encounters at least one dashboard
- **THEN** the directory `output_dir/_working/dashboards_baseline/` SHALL be created if it does not exist

#### Scenario: Baseline file is not included in generated_artifacts
- **WHEN** the baseline file is written
- **THEN** it SHALL NOT be added to the `generated_artifacts` state dict (which feeds validation and final output)

#### Scenario: Baseline is byte-identical to render_dashboard output
- **WHEN** the baseline is written for a dashboard
- **THEN** its content SHALL be identical to the output of `render_dashboard()` for that dashboard

#### Scenario: No baselines written for workbooks without dashboards
- **WHEN** the workbook inventory has no dashboards
- **THEN** no `_working/` directory or baseline files SHALL be created

### Requirement: Baseline enables before/after diff

The system SHALL preserve both the baseline (`_working/dashboards_baseline/`) and the enriched version (`lookml/dashboards/`) so users can diff the two to see what the LLM changed.

#### Scenario: Both files exist after successful enrichment
- **WHEN** the generate phase completes for a dashboard with successful LLM enrichment
- **THEN** both `_working/dashboards_baseline/<name>.dashboard.lkml` and `lookml/dashboards/<name>.dashboard.lkml` SHALL exist
