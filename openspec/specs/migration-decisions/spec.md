## ADDED Requirements

### Requirement: Support auto mode without human interaction

The system SHALL provide an auto mode in which the migration pipeline runs end-to-end without pausing for human input, applies configured default policies for ambiguous or unsupported items, and records every decision.

#### Scenario: High-confidence auto decision proceeds without prompting
- **WHEN** auto mode encounters an object whose classification confidence meets or exceeds the configured threshold
- **THEN** the system proceeds with the decision and records it in the decision log without pausing

#### Scenario: Low-confidence auto decision uses configured default
- **WHEN** auto mode encounters an object below the confidence threshold
- **THEN** the system applies the configured default behavior (e.g., `unsupported_behavior: document_only`), records a warning, and proceeds

#### Scenario: Auto mode never pauses
- **WHEN** the auto-mode workflow runs to completion
- **THEN** the workflow state never enters a paused-for-decision state and produces all required artifacts

### Requirement: Support assisted mode with structured decision requests

The system SHALL provide an assisted mode that emits a structured decision request and pauses when configured triggers fire, and SHALL accept a structured decision response and resume.

Triggers that require human review in assisted mode include: confidence below threshold, unknown join cardinality, unsupported or high-risk calculation, unresolvable name collision, ambiguous field type, fanout-prone measure, detected LOD expression, detected table calculation, malformed LLM output, low-confidence LLM output, and LLM call failure where the decision cannot be safely made deterministically.

#### Scenario: Low-confidence decision emits a structured request
- **WHEN** assisted mode encounters a decision below the confidence threshold
- **THEN** the system emits a `DecisionRequest` object containing `decision_id`, `object_id`, `object_name`, `reason`, `confidence`, and a list of clear `options` (each with `id`, `label`, `recommended` flag)

#### Scenario: Human decision is applied and recorded
- **WHEN** a `DecisionResponse` containing the chosen `option_id` is provided for a previously emitted `DecisionRequest`
- **THEN** the system applies the chosen option, records the human decision in the decision log with provenance `human`, and resumes downstream processing

#### Scenario: Decision request presents discrete options, not free-form prompts
- **WHEN** any decision request is emitted
- **THEN** the request contains a non-empty `options` array with at least one option flagged `recommended: true`, and no free-form natural-language question

#### Scenario: Workflow pauses and resumes in assisted mode
- **WHEN** assisted mode emits a decision request
- **THEN** the workflow serializes its state, exits, and on subsequent invocation with a matching `DecisionResponse` resumes from the saved state without re-running prior deterministic stages

### Requirement: Maintain an auditable decision log

The system SHALL record every migration decision (automatic and human) in a single decision log, where each entry includes at minimum: `run_id`, `object_id`, `object_type`, `original_name`, `decision`, `confidence`, `reason`, `assumptions`, `human_review_recommended`, and, when LLM-assisted, `provider`, `model`, `input_summary`, and `output_summary`.

#### Scenario: Auto-mode decision log entry
- **WHEN** auto mode produces a decision deterministically
- **THEN** the decision log entry contains the required fields and sets `provider` and `model` to `null`

#### Scenario: LLM-assisted decision log entry
- **WHEN** a decision is informed by an OpenAI call
- **THEN** the decision log entry sets `provider` to `openai`, `model` to the configured model name, and includes `input_summary` and `output_summary` strings that do not contain redacted sensitive metadata

#### Scenario: Final decision log includes automatic and human decisions
- **WHEN** an assisted-mode run completes
- **THEN** the decision log contains both automatic decisions and any decisions resolved by `DecisionResponse`, distinguishable by a `source` field of `auto` or `human`

### Requirement: Track unsupported features

The system SHALL record every unsupported feature encountered during a run in an unsupported-features report containing, per entry: feature type, source object, reason, and recommended next action.

#### Scenario: Unsupported feature is recorded
- **WHEN** a Tableau construct is classified as unsupported
- **THEN** an unsupported-features report entry is created with `feature_type`, `source_object_id`, `reason`, and `recommended_next_action`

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

### Requirement: Persist field overrides to disk

The system SHALL persist accepted field LookML overrides to `{run_dir}/field_overrides.json` as an array of override entries.

#### Scenario: First override creates the file
- **GIVEN** no `field_overrides.json` exists for run `run-abc`
- **WHEN** a field override is accepted for `order_facts.profit_ratio`
- **THEN** `field_overrides.json` is created containing one entry with `field`, `view`, `lookml`, and `accepted_at` (ISO timestamp)

#### Scenario: Subsequent override appends to file
- **GIVEN** `field_overrides.json` already contains 2 entries
- **WHEN** a third field override is accepted
- **THEN** the file contains 3 entries

#### Scenario: Override for same field replaces existing entry
- **GIVEN** `field_overrides.json` contains an entry for `order_facts.profit_ratio`
- **WHEN** a new override is accepted for the same field
- **THEN** the file contains exactly one entry for `order_facts.profit_ratio` with the updated LookML and timestamp

### Requirement: Apply overrides merges human LookML into generated artifacts

The system SHALL provide an `apply_overrides()` function that reads `field_overrides.json` and patches the corresponding `.lkml` files by replacing the auto-generated field blocks with the human-accepted LookML.

#### Scenario: Override replaces field block in .lkml file
- **GIVEN** `lookml/views/order_facts.view.lkml` contains an auto-generated `measure: profit_ratio { ... }` block
- **AND** `field_overrides.json` has an override for `order_facts.profit_ratio` with different LookML
- **WHEN** `apply_overrides(run_dir)` is called
- **THEN** the `measure: profit_ratio` block in the `.lkml` file is replaced with the override LookML

#### Scenario: Fields without overrides are unchanged
- **GIVEN** `lookml/views/order_facts.view.lkml` contains 10 fields, 1 of which has an override
- **WHEN** `apply_overrides(run_dir)` is called
- **THEN** the other 9 fields remain exactly as auto-generated

#### Scenario: Apply overrides with empty overrides file is a no-op
- **GIVEN** `field_overrides.json` is empty or does not exist
- **WHEN** `apply_overrides(run_dir)` is called
- **THEN** no `.lkml` files are modified
