## ADDED Requirements

### Requirement: LLM-driven LookML generation
The generate phase SHALL use the LLM to produce LookML files directly from the enriched semantic model, replacing template-based rendering. The LLM SHALL use the full workbook context (all views, relationships, classifications) to generate contextually appropriate LookML. Additionally, the generate phase SHALL produce a model file with explore definitions after all view files are generated.

#### Scenario: View file generated with meaningful content
- **WHEN** the enriched semantic model contains a view with classified fields
- **THEN** the LLM generates a `.view.lkml` file with appropriate dimensions, measures, dimension_groups, labels, descriptions, and SQL expressions

#### Scenario: Model file generated with explores
- **WHEN** the enriched semantic model contains views with inferred or explicit relationships
- **THEN** the generate phase produces a `.model.lkml` file with explore definitions including joins with correct relationship types and `sql_on` clauses

#### Scenario: Model file generated without relationships
- **WHEN** the enriched semantic model contains views but no relationships
- **THEN** the generate phase produces a `.model.lkml` file with simple explore definitions (no joins) for each view

#### Scenario: Unsupported fields excluded from LookML
- **WHEN** a field is classified as unsupported or needs_human_review
- **THEN** it is NOT emitted as valid LookML; instead it is documented in the migration report

### Requirement: Context-aware type selection
The LLM SHALL select LookML types based on the full field context (data category, aggregation default, role, formula) rather than a static type map.

#### Scenario: Aggregate ratio uses type number
- **WHEN** a calculated field divides two SUM aggregations
- **THEN** the LLM generates a measure with `type: number` and a SQL expression using `NULLIF` for denominator protection

#### Scenario: Count distinct for string measures
- **WHEN** a string field has role "measure" and default aggregation "COUNT_DISTINCT"
- **THEN** the LLM generates a measure with `type: count_distinct`

### Requirement: LookML descriptions from context
The LLM SHALL generate meaningful `description` fields for dimensions and measures based on the field's business context, formula, and original Tableau name.

#### Scenario: Calculated field gets a description
- **WHEN** a field named `profit_margin` has formula `SUM([Profit]) / SUM([Sales])`
- **THEN** the generated LookML includes a description like "Profit as a percentage of sales revenue"

#### Scenario: Traceability to original name
- **WHEN** a field was renamed from its original Tableau name
- **THEN** the generated LookML includes the original Tableau name in the label or a comment

### Requirement: Reasoning record per generated object
Each generated LookML object (view, dimension, measure, explore) SHALL have a corresponding reasoning record in the reasoning log explaining what was generated and why.

#### Scenario: Measure generation includes reasoning
- **WHEN** a measure is generated in LookML
- **THEN** a reasoning record documents: the source field, why it was classified as a measure, the LookML type chosen, the SQL expression, and any special handling (e.g., NULLIF)

### Requirement: Parameter-only views use parameter blocks without sql_table_name

Tableau parameters are runtime user-input variables with no backing database table. The generate phase SHALL recognize parameter-only views and produce structurally valid LookML.

#### Scenario: Parameter-only view omits sql_table_name and uses parameter blocks
- **WHEN** a view's semantic model contains only fields with `is_parameter: true`
- **THEN** the generated `.view.lkml` MUST NOT include `sql_table_name`
- **AND** every field MUST be rendered as a `parameter:` block — never `dimension:` or `measure:`
- **AND** the `parameter:` block MUST include `type:` and `default_value:` where present

### Requirement: Write artifacts via tool
The generate phase SHALL write LookML files via the `write_lookml_file` tool, not directly to the filesystem.

#### Scenario: LookML written via tool
- **WHEN** the LLM generates LookML content
- **THEN** it calls `write_lookml_file(path, content)` to write the file
- **THEN** the path and content are recorded in `generated_artifacts` in state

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

### Requirement: Dashboard enrichment skipped on retry when artifact exists

On refinement retries, the generate phase SHALL NOT re-invoke the LLM enrichment loop for dashboards that already have a generated artifact from the first pass.

#### Scenario: Dashboard artifact preserved on retry
- **WHEN** `refinement_count > 0` and a dashboard artifact already exists in `generated_artifacts`
- **THEN** the existing artifact is carried forward unchanged and the enrichment ReAct loop is not invoked for that dashboard
