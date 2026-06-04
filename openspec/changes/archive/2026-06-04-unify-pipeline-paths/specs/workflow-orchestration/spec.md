## MODIFIED Requirements

### Requirement: Provide a LangGraph-compatible workflow with explicit nodes

The system SHALL implement a LangGraph `StateGraph` with four phase nodes: `ingest`, `analyze`, `generate`, and `validate`. The `ingest` phase reuses existing `load_workbook()` and `extract_inventory()` logic AND additionally calls `normalize_inventory()` and `build_graph()` (semantic) to produce normalized output and a semantic graph. The `analyze`, `generate`, and `validate` phases are LLM-driven using the ReAct pattern with tool-calling. A conditional edge from `validate` routes back to `generate` on failure (bounded to 2 retries). A conditional edge from `analyze` routes to END when `stop_after` is set to `"analyze"`.

#### Scenario: Phases execute in order
- **WHEN** the workflow runs on a valid input with no `stop_after` set
- **THEN** phases execute in order: ingest → analyze → generate → validate

#### Scenario: Ingest produces normalized model and semantic graph
- **WHEN** the ingest phase completes on a valid workbook
- **THEN** `raw_inventory`, `normalized_model` (JSON string), and `semantic_graph_json` (JSON string) are all populated in state

#### Scenario: Analyze consumes normalized datasources
- **WHEN** the analyze phase runs
- **THEN** it deserializes `normalized_model` from state and passes each `NormalizedDatasource` to the deterministic baseline builder

#### Scenario: Validation feedback loop
- **WHEN** the validate phase detects issues in generated LookML
- **THEN** execution routes back to the generate phase with refinement feedback, up to 2 times

#### Scenario: Early stop after analyze
- **WHEN** `state["config"]["stop_after"]` is `"analyze"`
- **THEN** the graph routes from analyze to END, skipping generate and validate

#### Scenario: Failure in ingest halts downstream phases
- **WHEN** the ingest phase fails (invalid file, parse error)
- **THEN** analyze, generate, and validate do not execute
