## ADDED Requirements

### Requirement: Generate phase produces dashboard LookML files

The `run_generate_phase` SHALL produce `.dashboard.lkml` files in addition to `.view.lkml` and `.model.lkml` files. Dashboard files SHALL be added to the `generated_artifacts` state dict so they flow through validation and reporting.

#### Scenario: Dashboard files appear in generated_artifacts
- **WHEN** the generate phase completes for a workbook with dashboards
- **THEN** `state["generated_artifacts"]` contains entries with keys ending in `.dashboard.lkml`

#### Scenario: Dashboard files validated alongside views
- **WHEN** the validate phase runs
- **THEN** `.dashboard.lkml` files in `generated_artifacts` are passed through `validate_lookml_syntax` like view and model files

#### Scenario: No dashboard artifacts for dashboard-less workbooks
- **WHEN** the generate phase completes for a workbook with no dashboards
- **THEN** no `.dashboard.lkml` entries exist in `generated_artifacts`

### Requirement: Dashboard enrichment uses existing ReAct loop machinery

The LLM enrichment for dashboards SHALL reuse `_run_react_loop` and the closure-based `write_lookml_file` tool, following the same pattern as view generation.

#### Scenario: ReAct loop called per dashboard
- **WHEN** the generate phase processes dashboards
- **THEN** `_run_react_loop` is called once per dashboard with the `generate_dashboard` system prompt

#### Scenario: write_lookml_file tool captures dashboard content
- **WHEN** the LLM calls `write_lookml_file` during dashboard enrichment
- **THEN** the content is captured in the `artifacts` closure dict and written to disk

### Requirement: Enriched dashboards written to lookml/dashboards/

The LLM-enriched dashboard content SHALL be written to `output_dir/lookml/dashboards/<name>.dashboard.lkml`.

#### Scenario: Enriched dashboard file path
- **WHEN** a dashboard named `executive_overview` is enriched
- **THEN** the file is written to `output_dir/lookml/dashboards/executive_overview.dashboard.lkml`

#### Scenario: dashboards directory created on first dashboard
- **WHEN** the generate phase writes its first dashboard file
- **THEN** `output_dir/lookml/dashboards/` is created if it does not exist
