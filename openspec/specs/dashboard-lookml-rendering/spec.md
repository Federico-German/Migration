## ADDED Requirements

### Requirement: Map Tableau mark types to Looker visualization types

The system SHALL map Tableau worksheet mark types to Looker dashboard visualization types using a deterministic lookup table. Unrecognized or missing mark types SHALL fall back to `looker_column` with a comment indicating the original mark type.

#### Scenario: Bar mark maps to looker_bar
- **WHEN** a worksheet has `mark_type="Bar"`
- **THEN** the dashboard element `type` is `looker_bar`

#### Scenario: Pie mark maps to looker_pie
- **WHEN** a worksheet has `mark_type="Pie"`
- **THEN** the dashboard element `type` is `looker_pie`

#### Scenario: Area mark maps to looker_area
- **WHEN** a worksheet has `mark_type="Area"`
- **THEN** the dashboard element `type` is `looker_area`

#### Scenario: Line mark maps to looker_line
- **WHEN** a worksheet has `mark_type="Line"`
- **THEN** the dashboard element `type` is `looker_line`

#### Scenario: Square mark maps to looker_grid
- **WHEN** a worksheet has `mark_type="Square"`
- **THEN** the dashboard element `type` is `looker_grid`

#### Scenario: Circle mark maps to looker_scatter
- **WHEN** a worksheet has `mark_type="Circle"`
- **THEN** the dashboard element `type` is `looker_scatter`

#### Scenario: Text mark maps to single_value
- **WHEN** a worksheet has `mark_type="Text"`
- **THEN** the dashboard element `type` is `single_value`

#### Scenario: Map mark maps to looker_map
- **WHEN** a worksheet has `mark_type="Map"`
- **THEN** the dashboard element `type` is `looker_map`

#### Scenario: Polygon mark maps to looker_map
- **WHEN** a worksheet has `mark_type="Polygon"`
- **THEN** the dashboard element `type` is `looker_map`

#### Scenario: Automatic mark falls back to looker_column with comment
- **WHEN** a worksheet has `mark_type="Automatic"`
- **THEN** the dashboard element `type` is `looker_column` and the output includes a comment `# Original Tableau mark: Automatic — verify visualization type`

#### Scenario: Missing mark type falls back to looker_column with comment
- **WHEN** a worksheet has `mark_type=None`
- **THEN** the dashboard element `type` is `looker_column` and the output includes a comment `# Original Tableau mark: unknown — verify visualization type`

#### Scenario: Mark type mapping is case-insensitive
- **WHEN** a worksheet has `mark_type="bar"` (lowercase)
- **THEN** the dashboard element `type` is `looker_bar`

### Requirement: Render a dashboard LookML file from a NormalizedDashboard

The system SHALL render a `.dashboard.lkml` file for each `NormalizedDashboard` in the semantic layer. Each file SHALL contain a dashboard definition with `title`, `layout: newspaper`, and one `elements` entry per referenced worksheet.

#### Scenario: Dashboard with multiple worksheets produces complete LookML
- **WHEN** a `NormalizedDashboard` references 3 worksheets with mark types Bar, Pie, and Area
- **THEN** the output contains a `- dashboard:` block with `title`, `layout: newspaper`, and 3 `elements` entries with correct `type` values

#### Scenario: Each element references the correct explore
- **WHEN** a worksheet's primary datasource normalizes to view name `attrition_data`
- **THEN** the corresponding dashboard element has `explore: attrition_data`

#### Scenario: Each element has a model reference
- **WHEN** a dashboard element is rendered
- **THEN** it includes `model: migrated`

#### Scenario: Each element includes normalized field list
- **WHEN** a worksheet uses fields `[Attrition]`, `[Department]`, and `[EmployeeCount]`
- **THEN** the dashboard element `fields` list contains the normalized LookML-qualified names (e.g., `view_name.attrition`, `view_name.department`, `view_name.employee_count`)

#### Scenario: Parameter fields are excluded from element field lists
- **WHEN** a worksheet references both regular fields and parameter fields
- **THEN** only regular fields appear in the dashboard element's `fields` list

#### Scenario: Dashboard with no worksheets produces empty elements
- **WHEN** a `NormalizedDashboard` has an empty `worksheet_names` list
- **THEN** the output contains a valid dashboard block with an empty `elements` list

#### Scenario: Dashboard element name is the normalized worksheet name
- **WHEN** a worksheet is named "No. of employees by Age group"
- **THEN** the dashboard element `name` is `no_of_employees_by_age_group`

#### Scenario: Worksheets not found in normalized model are skipped with warning
- **WHEN** a `NormalizedDashboard` references a worksheet name that does not exist in the normalized worksheets list
- **THEN** that worksheet is skipped and a warning is recorded

### Requirement: Dashboard generation is deterministic and LLM-free

The deterministic `render_dashboard()` function SHALL produce identical dashboard LookML output for identical input and SHALL NOT call any LLM provider. This deterministic output now serves as the **baseline** for LLM enrichment, rather than the final output. The baseline is written to `_working/dashboards_baseline/` and the LLM-enriched version is written to `dashboards/` (relative to `output_dir`, outside the `lookml/` tree). The `write_run_artifacts` step is responsible for placing the final copy under `lookml/dashboards/`.

#### Scenario: Identical input produces identical dashboard baseline
- **WHEN** the same `NormalizedSemanticLayer` is rendered twice
- **THEN** the resulting dashboard LookML baseline strings are byte-identical

#### Scenario: No LLM calls during deterministic baseline generation
- **WHEN** the `render_dashboard()` function executes
- **THEN** no LLM provider method is invoked

#### Scenario: Baseline is the input to LLM enrichment
- **WHEN** the generate phase processes a dashboard
- **THEN** the deterministic baseline content is passed to the LLM enrichment ReAct loop as the starting point

#### Scenario: Dashboard files are written outside the lookml tree during generation
- **WHEN** the generate phase writes an enriched (or fallback) dashboard file
- **THEN** the file path SHALL be `output_dir/dashboards/{name}.dashboard.lkml`, not under `output_dir/lookml/`

#### Scenario: No duplicate dashboard files in final output
- **WHEN** `write_run_artifacts` copies lkml artifacts into `output_dir/lookml/`
- **THEN** each dashboard file SHALL appear exactly once under `output_dir/lookml/dashboards/`
- **AND** no `output_dir/lookml/lookml/` directory SHALL exist

### Requirement: render_dashboard called from the agent pipeline generate phase

The `render_dashboard()` function in `lookml/dashboard.py` SHALL be called from `run_generate_phase` in `agent/phases.py` for each dashboard in the `NormalizedSemanticLayer`. The function is no longer only reachable via the dead `lookml/writer.py` orchestrator.

#### Scenario: Dashboards rendered when present in normalized model
- **WHEN** the `NormalizedSemanticLayer` deserialized from `state["normalized_model"]` contains dashboards
- **THEN** `render_dashboard()` is called once per dashboard

#### Scenario: No dashboard rendering when normalized model has no dashboards
- **WHEN** the `NormalizedSemanticLayer` has an empty `dashboards` list
- **THEN** `render_dashboard()` is not called and no dashboard files are produced

#### Scenario: Worksheets and datasources passed correctly to renderer
- **WHEN** `render_dashboard()` is called
- **THEN** it receives the `NormalizedWorksheet` list and `NormalizedDatasource` list from the deserialized `NormalizedSemanticLayer`

#### Scenario: Dashboard artifacts use output_dir/dashboards as generation directory
- **WHEN** `run_generate_phase` sets up the dashboard output directory
- **THEN** `dashboards_dir` SHALL be `Path(output_dir) / "dashboards"` (not `Path(output_dir) / "lookml" / "dashboards"`)

### Requirement: lookml/writer.py orchestrator removed

**Reason**: `write_lookml_project()` in `lookml/writer.py` was dead code — no production code path called it. Its existence created the false appearance of a second pipeline. The renderers it imported (`render_view` from `renderer.py`, `render_dashboard` from `dashboard.py`) remain in their own modules.

**Migration**: Any test that previously imported from `lookml/writer.py` SHALL import directly from `lookml/renderer.py` or `lookml/dashboard.py`.
