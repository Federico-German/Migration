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
