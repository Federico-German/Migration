## ADDED Requirements

### Requirement: LangGraph StateGraph with phase nodes
The system SHALL implement a LangGraph `StateGraph` with four primary phase nodes: `ingest`, `analyze`, `generate`, and `validate`. Each phase node SHALL call the LLM with a phase-specific system prompt and have access to the full tool set via the ReAct pattern.

#### Scenario: Graph executes phases in order
- **WHEN** a migration is started with a valid input
- **THEN** the graph executes phases in order: ingest → analyze → generate → validate

#### Scenario: Phase node uses phase-specific system prompt
- **WHEN** the `analyze` phase node is invoked
- **THEN** the LLM receives the analyze-specific system prompt (semantic layer architect role)

#### Scenario: Phase node has access to tools
- **WHEN** any phase node is invoked
- **THEN** the LLM can call any tool in the combined tool set (custom tools + optional MCP tools)

### Requirement: Validation feedback loop
The system SHALL implement a conditional edge from `validate` back to `generate` when validation fails. The loop SHALL be bounded to a maximum of 2 retries.

#### Scenario: Validation passes on first attempt
- **WHEN** the validate phase finds no issues
- **THEN** the graph proceeds to completion without looping

#### Scenario: Validation fails and retries generation
- **WHEN** the validate phase finds issues in the generated LookML
- **THEN** the graph sets `needs_refinement=True` and `refinement_feedback` with the issues, and routes back to `generate`

#### Scenario: Maximum retries exceeded
- **WHEN** generation has been retried 2 times and validation still fails
- **THEN** the graph marks affected objects as `needs_human_review` and proceeds to completion

### Requirement: Human-in-the-loop via interrupt_before
The system SHALL use LangGraph's `interrupt_before` mechanism for human-in-the-loop decisions in assisted mode, replacing the file-based `DecisionEngine` pause/resume.

#### Scenario: Assisted mode interrupts for low-confidence decision
- **WHEN** the agent identifies a decision requiring human input (confidence below threshold, unsupported feature, ambiguous classification) in assisted mode
- **THEN** the graph interrupts before the relevant node with a structured decision request

#### Scenario: Auto mode does not interrupt
- **WHEN** the agent runs in auto mode
- **THEN** the graph never interrupts; all decisions are made automatically and logged

#### Scenario: Resume after human input
- **WHEN** a human provides a decision response after an interrupt
- **THEN** the graph resumes from the checkpoint and continues execution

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

### Requirement: Agent graph supports early stop after a named phase

The system SHALL support a `stop_after` configuration key in `state["config"]` that causes the graph to route to END after the specified phase completes, skipping subsequent phases.

#### Scenario: stop_after analyze skips generate and validate
- **WHEN** `state["config"]["stop_after"]` is set to `"analyze"`
- **THEN** the graph executes ingest and analyze, then routes to END without executing generate or validate

#### Scenario: stop_after not set runs all phases
- **WHEN** `state["config"]` does not contain a `stop_after` key
- **THEN** the graph executes all phases: ingest → analyze → generate → validate

### Requirement: Future multi-agent expansion
The system SHALL structure each phase node as a standalone function that can be replaced by a LangGraph subgraph without changing the outer graph's state contract or edge definitions.

#### Scenario: Phase node is a replaceable function
- **WHEN** the `analyze` node is replaced with a subgraph that has its own internal reasoning loop
- **THEN** the outer graph continues to function with the same state contract and edges
