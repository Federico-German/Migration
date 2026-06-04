## MODIFIED Requirements

### Requirement: MigrationState schema
The system SHALL use a `TypedDict`-based `MigrationState` as the shared state for the LangGraph graph, with sections for input, raw inventory, normalized model, semantic graph, semantic model, reasoning log, migration plan, generated artifacts, validation results, and human-in-the-loop fields.

#### Scenario: State carries raw inventory from ingest to analyze
- **WHEN** the ingest phase completes
- **THEN** `raw_inventory` is populated in state and accessible to the analyze phase

#### Scenario: State carries normalized model from ingest to analyze
- **WHEN** the ingest phase completes
- **THEN** `normalized_model` (JSON string of `NormalizedWorkbook`) is populated in state and accessible to the analyze phase

#### Scenario: State carries semantic graph from ingest
- **WHEN** the ingest phase completes
- **THEN** `semantic_graph_json` (JSON string of the semantic graph) is populated in state

#### Scenario: Reasoning log is append-only
- **WHEN** the analyze phase produces reasoning records
- **THEN** each record is appended to `reasoning_log` without overwriting previous entries

#### Scenario: State carries messages for LLM context
- **WHEN** the LLM is invoked in any phase
- **THEN** it receives the accumulated `messages` list as conversation context

## ADDED Requirements

### Requirement: Agent graph supports early stop after a named phase

The system SHALL support a `stop_after` configuration key in `state["config"]` that causes the graph to route to END after the specified phase completes, skipping subsequent phases.

#### Scenario: stop_after analyze skips generate and validate
- **WHEN** `state["config"]["stop_after"]` is set to `"analyze"`
- **THEN** the graph executes ingest and analyze, then routes to END without executing generate or validate

#### Scenario: stop_after not set runs all phases
- **WHEN** `state["config"]` does not contain a `stop_after` key
- **THEN** the graph executes all phases: ingest → analyze → generate → validate
