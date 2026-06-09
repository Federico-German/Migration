## ADDED Requirements

### Requirement: Produce required migration artifacts every run

The system SHALL produce the following artifacts on every successful run: `reports/migration_report.md`, `reports/decision_log.md`, `reports/field_mapping.csv`, `reports/unsupported_features.md`, `reports/warnings.md`, `reports/validation_report.md`, `semantic_graph.json`, `inventory.json`, and `normalized_semantic_model.json`. When LLM features were used, the system SHALL ALSO produce `llm/llm_audit_log.json`. The CLI layer SHALL call `write_run_artifacts()` after the LangGraph graph invocation completes, constructing a `MigrationRunResult` from the final graph state.

#### Scenario: All required artifacts exist after a successful migrate run
- **WHEN** a migrate run completes successfully
- **THEN** every required artifact listed above exists under the configured `--output` directory

#### Scenario: Analysis artifacts exist after a successful analyze run
- **WHEN** an analyze run completes successfully
- **THEN** `inventory.json`, `normalized_semantic_model.json`, `semantic_graph.json`, and report stubs exist under the configured `--output` directory

#### Scenario: MigrationRunResult is constructed from graph state
- **WHEN** the graph invocation completes
- **THEN** a `build_result()` adapter function maps the final state fields (`normalized_model`, `semantic_graph_json`, `semantic_model`, `reasoning_log`) to `MigrationRunResult` attributes (`inventory_json`, `semantic_graph_json`, `field_mappings`, `decision_log`, etc.)

#### Scenario: LLM audit log is present only when LLM was used
- **WHEN** a run uses no OpenAI calls
- **THEN** `llm/llm_audit_log.json` is not created

#### Scenario: LLM audit log is present when LLM was used
- **WHEN** a run includes at least one OpenAI call
- **THEN** `llm/llm_audit_log.json` exists and contains one record per LLM call with provider, model, input summary, output summary, decision, confidence, reason, and `human_review_recommended`

### Requirement: Field mapping report content

The system SHALL include in `field_mapping.csv` one row per unique source field with the columns: `tableau_name`, `normalized_name`, `target_lookml_object`, `classification`, `confidence`, `status`. Parameter fields SHALL have `target_lookml_object` and `classification` set to `"parameter"`. The CSV SHALL NOT contain duplicate rows caused by the same field appearing in multiple views due to cross-datasource contamination.

#### Scenario: Field mapping rows are populated
- **WHEN** a migrated field is recorded
- **THEN** its row in `field_mapping.csv` contains all six required columns

#### Scenario: Parameter field is classified as "parameter" in CSV
- **WHEN** a parameter field with `is_parameter=True` and `lookml_type="parameter"` is included in the semantic model
- **THEN** its `field_mapping.csv` row has `target_lookml_object="parameter"` and `classification="parameter"`

#### Scenario: Parameter field status is "mapped"
- **WHEN** a parameter field appears in the CSV
- **THEN** its `status` column is `"mapped"` (not `"unsupported"`)

#### Scenario: No duplicate rows from cross-datasource fields
- **WHEN** a workbook has multiple datasources and the pipeline correctly attributes fields to their owning datasource
- **THEN** `field_mapping.csv` contains exactly one row per unique field, and the total field count matches the sum of unique fields across all datasources

#### Scenario: Total field count matches unique fields
- **WHEN** a workbook has 34 fields in the main datasource and 1 parameter in the Parameters datasource
- **THEN** `field_mapping.csv` contains exactly 35 rows (excluding the header)

### Requirement: Decision log records reasons and assumptions

The system SHALL include in `decision_log.md` (or an equivalent JSON sidecar referenced by the markdown) every decision with the required fields from the `migration-decisions` capability, including reasons and assumptions, and for LLM-assisted decisions the provider and model.

#### Scenario: Decision log entries include reasons and assumptions
- **WHEN** any decision is recorded
- **THEN** the decision log entry includes a non-empty `reason` and an `assumptions` list (possibly empty)

#### Scenario: LLM-assisted decisions record provider and model
- **WHEN** an LLM-assisted decision is recorded
- **THEN** the entry's `provider` is `openai` and `model` matches the configured model name

### Requirement: Unsupported features report content

The system SHALL include in `unsupported_features.md` one entry per unsupported construct with: `feature_type`, `source_object`, `reason`, and `recommended_next_action`.

#### Scenario: Unsupported entry populated
- **WHEN** an unsupported feature is detected
- **THEN** an entry with all four fields is present in `unsupported_features.md`

### Requirement: Warnings included in migration summary

The system SHALL summarize all recorded warnings in `migration_report.md`.

#### Scenario: Warnings appear in the migration summary
- **WHEN** warnings were recorded during a run
- **THEN** `migration_report.md` lists them grouped by source stage

### Requirement: Reports never include secrets

The system SHALL exclude API keys, database passwords, connection strings, and other sensitive metadata from every report and the LLM audit log.

#### Scenario: No sensitive metadata in reports
- **WHEN** any report or the LLM audit log is generated
- **THEN** redacted fields (API keys, passwords, full connection strings, server hostnames where applicable) do not appear in the file content
