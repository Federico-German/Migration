## ADDED Requirements

### Requirement: Single run_pipeline entry point
The system SHALL provide a `run_pipeline()` function in `tableau_migrate.pipeline` that is the sole authoritative path for executing the migration pipeline.

#### Scenario: Basic invocation with a file path
- **WHEN** `run_pipeline(input_path=<twb_file>, output_dir=<dir>)` is called
- **THEN** the function creates a `RunLogger`, writes `.running`, executes the graph, writes artifacts, writes `.complete`, and returns `final_state`

#### Scenario: Invocation with a folder path
- **WHEN** `run_pipeline(input_path=<folder>, output_dir=<dir>)` is called with a folder containing Tableau files
- **THEN** the function passes the folder path as `state["input_path"]` and the graph resolves the files via `scan_input_folder`

#### Scenario: run_id is generated when not supplied
- **WHEN** `run_pipeline()` is called without a `run_id` argument
- **THEN** a UUID4 string is generated and used as the run identifier

#### Scenario: run_id is used when supplied
- **WHEN** `run_pipeline(run_id="abc-123", ...)` is called
- **THEN** `"abc-123"` is used as the run identifier for `RunLogger` and returned in the final state

### Requirement: initial_state built in one place
The system SHALL build `initial_state` exclusively inside `run_pipeline()`.

#### Scenario: State contains all required keys
- **WHEN** `run_pipeline()` is called
- **THEN** `initial_state` contains all keys required by the graph: `input_path`, `output_dir`, `mode`, `config`, `raw_inventory`, `normalized_model`, `semantic_graph_json`, `semantic_model`, `reasoning_log`, `generated_artifacts`, `migration_plan`, `validation_results`, `needs_refinement`, `refinement_feedback`, `refinement_count`, `decision_log`, `unsupported_features`, `pending_human_decisions`, `human_responses`, `messages`

#### Scenario: stop_after injects into config
- **WHEN** `run_pipeline(stop_after="analyze")` is called
- **THEN** `state["config"]["stop_after"]` equals `"analyze"`

### Requirement: Status marker files written by run_pipeline
The system SHALL write `.running`, `.complete`, and `.failed` marker files inside `output_dir` during every `run_pipeline()` invocation.

#### Scenario: .running written before graph execution
- **WHEN** `run_pipeline()` is called
- **THEN** `output_dir/.running` exists before the graph starts

#### Scenario: .complete written on success
- **WHEN** `run_pipeline()` completes without exception
- **THEN** `output_dir/.complete` exists and `output_dir/.running` does not

#### Scenario: .failed written on exception
- **WHEN** the graph raises an exception during execution
- **THEN** `output_dir/.failed` exists and `output_dir/.running` does not

### Requirement: RunLogger is the only event channel
The system SHALL use `RunLogger` to emit all pipeline events (phase_start, phase_end, node events, run_end) and SHALL NOT use any secondary event-writing mechanism.

#### Scenario: events.jsonl written via RunLogger
- **WHEN** `run_pipeline()` executes the graph
- **THEN** `output_dir/events.jsonl` contains at least a `run_start` and a `run_end` event written by `RunLogger`

#### Scenario: run_end event emitted after completion
- **WHEN** `run_pipeline()` completes (success or failure)
- **THEN** a `run_end` event is emitted with `duration_ms`, `total_tokens`, `needs_refinement`, `refinement_count`

### Requirement: graph.stream used for graph invocation
The system SHALL invoke the graph using `.stream()` and accumulate node outputs into `final_state`.

#### Scenario: Node events emitted during streaming
- **WHEN** the graph streams node outputs
- **THEN** each node chunk is emitted as a `RunLogger` event of type `node`

#### Scenario: final_state accumulates all node outputs
- **WHEN** `run_pipeline()` returns
- **THEN** `final_state` contains the merged outputs of all streamed nodes
