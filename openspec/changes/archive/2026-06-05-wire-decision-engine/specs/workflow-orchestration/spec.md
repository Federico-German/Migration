## MODIFIED Requirements

### Requirement: Provide a LangGraph-compatible workflow with explicit nodes

The graph adds a `decide` node between `analyze` and `generate`, making the topology: `ingest → analyze → decide → generate → validate`.

#### Scenario: Decide node executes between analyze and generate
- **GIVEN** a valid workbook input with no `stop_after` set
- **WHEN** the pipeline runs
- **THEN** phases execute in order: ingest → analyze → decide → generate → validate

#### Scenario: Early stop after analyze includes decide
- **GIVEN** `state["config"]["stop_after"]` is `"analyze"`
- **WHEN** the pipeline runs
- **THEN** the graph runs ingest → analyze → decide → END (generate and validate are skipped)

### Requirement: Workflow state schema

`MigrationState` adds two new append-only fields: `decision_log` and `unsupported_features`, both using the same reducer pattern as `reasoning_log`.

#### Scenario: Decision log accumulates in state
- **WHEN** the decide phase appends entries to `decision_log`
- **THEN** the entries are available in state for `build_result` to read
