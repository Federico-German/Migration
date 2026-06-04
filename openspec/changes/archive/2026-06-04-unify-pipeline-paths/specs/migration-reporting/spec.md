## MODIFIED Requirements

### Requirement: Produce required migration artifacts every run

The system SHALL produce the following artifacts on every successful run: `reports/migration_report.md`, `reports/decision_log.md`, `reports/field_mapping.csv`, `reports/unsupported_features.md`, `reports/warnings.md`, `reports/validation_report.md`, `semantic_graph.json`, `inventory.json`, and `normalized_semantic_model.json`. When LLM features were used, the system SHALL ALSO produce `llm/llm_audit_log.json`. The CLI layer SHALL call `write_run_artifacts()` after the LangGraph graph invocation completes, constructing a `MigrationRunResult` from the final graph state.

#### Scenario: All required artifacts exist after a successful migrate run
- **WHEN** a migrate run completes successfully
- **THEN** every required artifact listed above exists under the configured `--output` directory

#### Scenario: Analysis artifacts exist after a successful analyze run
- **WHEN** an analyze run completes successfully
- **THEN** `inventory.json`, `normalized_semantic_model.json`, `semantic_graph.json`, and report stubs exist under the configured `--output` directory

#### Scenario: LLM audit log is present only when LLM was used
- **WHEN** a run uses no OpenAI calls
- **THEN** `llm/llm_audit_log.json` is not created

#### Scenario: LLM audit log is present when LLM was used
- **WHEN** a run includes at least one OpenAI call
- **THEN** `llm/llm_audit_log.json` exists and contains one record per LLM call with provider, model, input summary, output summary, decision, confidence, reason, and `human_review_recommended`

#### Scenario: MigrationRunResult is constructed from graph state
- **WHEN** the graph invocation completes
- **THEN** a `build_result()` adapter function maps the final state fields (`normalized_model`, `semantic_graph_json`, `semantic_model`, `reasoning_log`) to `MigrationRunResult` attributes (`inventory_json`, `semantic_graph_json`, `field_mappings`, `decision_log`, etc.)
