## ADDED Requirements

### Requirement: Decide phase runs every classified field through DecisionEngine

The pipeline SHALL include a `decide` node between `analyze` and `generate` that processes every field in `semantic_model.views[*].fields` through `DecisionEngine.process()`, producing `MigrationDecisionLogEntry` records in state.

#### Scenario: Each field produces a decision log entry in auto mode
- **GIVEN** the analyze phase produced a semantic model with N fields across all views
- **WHEN** the decide phase runs in auto mode
- **THEN** `state["decision_log"]` contains exactly N `MigrationDecisionLogEntry` dicts, one per field

#### Scenario: Unsupported fields produce unsupported feature entries
- **GIVEN** a semantic model with fields where `lookml_type` is `"unsupported"` or `"needs_human_review"`
- **WHEN** the decide phase runs
- **THEN** `state["unsupported_features"]` contains one `UnsupportedFeatureEntry` dict per unsupported field

#### Scenario: Low-confidence fields are flagged for human review
- **GIVEN** a field with `confidence < 0.8`
- **WHEN** the decide phase processes it in auto mode
- **THEN** the decision log entry has `human_review_recommended=True` and a warning is recorded

#### Scenario: Decision log entries use view-qualified object IDs
- **GIVEN** two views each containing a field named `"amount"`
- **WHEN** the decide phase runs
- **THEN** the two decision log entries have distinct `object_id` values (e.g. `"view_a.amount"` and `"view_b.amount"`)

#### Scenario: Decide phase runs in analyze-only mode
- **GIVEN** `state["config"]["stop_after"]` is `"analyze"`
- **WHEN** the pipeline runs
- **THEN** the decide node still executes and `state["decision_log"]` is populated

### Requirement: Decision log entries flow to the decision_log.md report

#### Scenario: decision_log.md contains entries after a run
- **GIVEN** a completed pipeline run that produced decision log entries
- **WHEN** `write_run_artifacts` renders `decision_log.md`
- **THEN** the file contains one `## heading` per field with decision, confidence, reason, and source fields

### Requirement: Decide node is canonical source for unsupported features

#### Scenario: build_result reads unsupported features from state
- **GIVEN** the decide phase produced unsupported feature entries in state
- **WHEN** `build_result` constructs `MigrationRunResult`
- **THEN** `result.unsupported_features` comes from `state["unsupported_features"]`, not from re-scanning the semantic model
