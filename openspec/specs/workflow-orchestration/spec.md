## MODIFIED Requirements

### Requirement: Provide a LangGraph-compatible workflow with explicit nodes

The system SHALL implement a LangGraph `StateGraph` with five phase nodes: `ingest`, `analyze`, `decide`, `generate`, and `validate`. The `ingest` phase reuses existing `load_workbook()` and `extract_inventory()` logic AND additionally calls `normalize_inventory()` and `build_graph()` (semantic) to produce normalized output and a semantic graph. The `analyze`, `generate`, and `validate` phases are LLM-driven using the ReAct pattern with tool-calling. The `decide` phase is deterministic and runs every classified field through `DecisionEngine`. A conditional edge from `validate` routes back to `generate` on failure (bounded to 2 retries). A conditional edge from `decide` routes to END when `stop_after` is set to `"analyze"`.

#### Scenario: Phases execute in order
- **WHEN** the workflow runs on a valid input with no `stop_after` set
- **THEN** phases execute in order: ingest → analyze → decide → generate → validate

#### Scenario: Ingest produces normalized model and semantic graph
- **WHEN** the ingest phase completes on a valid workbook
- **THEN** `raw_inventory`, `normalized_model` (JSON string), and `semantic_graph_json` (JSON string) are all populated in state

#### Scenario: Analyze consumes normalized datasources
- **WHEN** the analyze phase runs
- **THEN** it deserializes `normalized_model` from state and passes each `NormalizedDatasource` to the deterministic baseline builder

#### Scenario: Early stop after analyze includes decide
- **WHEN** `state["config"]["stop_after"]` is `"analyze"`
- **THEN** the graph runs ingest → analyze → decide → END (generate and validate are skipped)

#### Scenario: Validation feedback loop
- **WHEN** the validate phase detects issues in generated LookML
- **THEN** execution routes back to the generate phase with refinement feedback, up to 2 times

#### Scenario: Failure in ingest halts downstream phases
- **WHEN** the ingest phase fails (invalid file, parse error)
- **THEN** analyze, generate, and validate do not execute

### Requirement: Pause and resume in assisted mode

The system SHALL use LangGraph's `interrupt_before` mechanism for human-in-the-loop decisions in assisted mode, replacing the file-based `DecisionEngine` pause/resume and `workflow_state.json` serialization.

#### Scenario: Assisted-mode interrupt
- **WHEN** the agent identifies a decision requiring human input in assisted mode
- **THEN** the graph interrupts via `interrupt_before` with a structured decision request

#### Scenario: Assisted-mode resume
- **WHEN** a human provides a decision response after an interrupt
- **THEN** the graph resumes from the LangGraph checkpoint and continues execution

### Requirement: Auto mode does not pause

The system SHALL run all phases to completion in auto mode without interrupting for human input.

#### Scenario: Auto-mode runs uninterrupted
- **WHEN** the workflow runs in auto mode against any input
- **THEN** it never interrupts and produces all required artifacts

### Requirement: Workflow state schema

The system SHALL use a `TypedDict`-based `MigrationState` as the shared state, replacing the Pydantic `WorkflowState`. The state SHALL include: `input_path`, `output_dir`, `mode`, `config`, `raw_inventory`, `normalized_model`, `semantic_graph_json`, `semantic_model`, `reasoning_log`, `decision_log`, `unsupported_features`, `migration_plan`, `generated_artifacts`, `validation_results`, `needs_refinement`, `refinement_feedback`, `pending_human_decisions`, `human_responses`, and `messages`. Both `decision_log` and `unsupported_features` use append-only reducers identical to `reasoning_log`.

#### Scenario: State carries data between phases
- **WHEN** the ingest phase populates `raw_inventory`
- **THEN** the analyze phase can read `raw_inventory` from state

#### Scenario: Reasoning log accumulates across phases
- **WHEN** analyze produces reasoning records and generate produces more
- **THEN** all records are in `reasoning_log` in chronological order
