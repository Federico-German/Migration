## ADDED Requirements

### Requirement: Provide a LangGraph-compatible workflow with explicit nodes

The system SHALL implement a graph-compatible workflow whose nodes are at minimum: `load_input`, `parse_tableau`, `extract_inventory`, `normalize_metadata`, `build_semantic_graph`, `classify_fields`, `translate_calculations`, `detect_risks`, `resolve_decisions`, `generate_lookml`, `generate_reports`, and `run_validation`.

#### Scenario: Nodes execute in declared order
- **WHEN** the workflow runs on a valid input
- **THEN** each listed node executes exactly once in the declared order, except where assisted mode pauses execution

### Requirement: Failure short-circuit

The system SHALL halt downstream node execution when an upstream node returns a structured error, and SHALL still write a partial validation report indicating which stage failed.

#### Scenario: Parsing failure halts downstream nodes
- **WHEN** `parse_tableau` returns a structured error
- **THEN** `extract_inventory` and all subsequent nodes do not execute, and `validation_report.md` records the failure stage

### Requirement: Pause and resume in assisted mode

The system SHALL allow the workflow to pause when a decision request is emitted in assisted mode and SHALL resume from the saved state on the next invocation with a matching decision response.

#### Scenario: Assisted-mode pause
- **WHEN** the workflow emits a decision request in assisted mode
- **THEN** the workflow serializes its state to disk, exits with a documented non-zero exit code, and does not execute any further nodes for that decision

#### Scenario: Assisted-mode resume
- **WHEN** the workflow is re-invoked with a `DecisionResponse` for a pending decision
- **THEN** it loads the saved state, applies the decision, and continues from the next node without re-running prior deterministic stages

### Requirement: Auto mode does not pause

The system SHALL run all workflow nodes to completion in auto mode without entering a paused state.

#### Scenario: Auto-mode runs uninterrupted
- **WHEN** the workflow runs in auto mode against any input
- **THEN** it never enters a paused state and produces all required artifacts

### Requirement: Workflow state schema

The system SHALL maintain a typed workflow state that includes at least: `inventory`, `semantic_graph`, `decisions`, `warnings`, `generated_files`, `validation_results`, and `llm_audit_records`.

#### Scenario: State fields populated as stages run
- **WHEN** each stage completes
- **THEN** the corresponding workflow state field is populated and remains available to downstream stages

### Requirement: Deterministic stages do not call OpenAI

The system SHALL NOT invoke OpenAI from `load_input`, `parse_tableau`, `extract_inventory`, `normalize_metadata`, `build_semantic_graph`, `generate_lookml`, `generate_reports`, or `run_validation`.

#### Scenario: Deterministic nodes are LLM-free
- **WHEN** any of the deterministic nodes execute
- **THEN** no OpenAI provider method is invoked from within those node functions
