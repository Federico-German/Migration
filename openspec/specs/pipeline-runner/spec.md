## ADDED Requirements

### Requirement: Single run_pipeline entry point
The system SHALL provide a `run_pipeline()` function in `tableau_migrate.pipeline` that is the sole authoritative path for executing the migration pipeline. Both the CLI and the API route call this function.

#### Scenario: Basic invocation with a file path
- **WHEN** `run_pipeline(input_path=<twb_file>, output_dir=<dir>)` is called
- **THEN** the function creates a `RunLogger`, writes `.running`, executes the graph via `graph.stream()`, writes artifacts, writes `.complete`, and returns `final_state`

#### Scenario: Invocation with a folder path
- **WHEN** `run_pipeline(input_path=<folder>, output_dir=<dir>)` is called with a folder containing Tableau files
- **THEN** the folder path is passed as `state["input_path"]` and the graph resolves the files via `scan_input_folder`

#### Scenario: run_id is generated when not supplied
- **WHEN** `run_pipeline()` is called without a `run_id` argument
- **THEN** a UUID4 string is generated and used as the run identifier

#### Scenario: run_id is used when supplied
- **WHEN** `run_pipeline(run_id="abc-123", ...)` is called
- **THEN** `"abc-123"` is used as the run identifier for `RunLogger` and threaded through `state["config"]["run_id"]`

### Requirement: initial_state built in one place
The system SHALL build `initial_state` exclusively inside `run_pipeline()`. No caller constructs it directly.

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
- **THEN** `output_dir/.running` exists before `graph.stream()` is called

#### Scenario: .complete written on success
- **WHEN** `run_pipeline()` completes without exception
- **THEN** `output_dir/.complete` exists and `output_dir/.running` does not

#### Scenario: .failed written on exception
- **WHEN** the graph raises an exception during execution
- **THEN** `output_dir/.failed` exists, `output_dir/.running` does not, and the exception is re-raised

### Requirement: events.jsonl written at run root
The system SHALL write `output_dir/events.jsonl` using the `{"type": ...}` schema consumed by the WebSocket tail route. This file is the real-time event channel for the webapp.

#### Scenario: events.jsonl contains run_start and run_end
- **WHEN** `run_pipeline()` executes
- **THEN** `output_dir/events.jsonl` contains at least a `{"type": "run_start"}` and a `{"type": "run_end"}` event

#### Scenario: Node events written per streamed chunk
- **WHEN** the graph streams node outputs
- **THEN** each chunk is written to `events.jsonl` as `{"type": "node", "node": "<name>", "data": ...}`

### Requirement: RunLogger writes structured phase log
The system SHALL also use `RunLogger` to write detailed structured events to `output_dir/logs/run_<run_id>.jsonl` for analytics and debugging.

#### Scenario: run_end event includes summary fields
- **WHEN** `run_pipeline()` completes
- **THEN** a `run_end` event is emitted via `RunLogger` with `duration_ms`, `total_tokens`, `needs_refinement`, `refinement_count`

### Requirement: graph.stream used for graph invocation
The system SHALL invoke the graph using `.stream()` and accumulate node outputs into `final_state`.

#### Scenario: final_state accumulates all node outputs
- **WHEN** `run_pipeline()` returns
- **THEN** `final_state` contains the merged outputs of all streamed nodes

### Requirement: Output directory includes _working subdirectory for intermediate artifacts

The pipeline output directory structure SHALL include a `_working/` subdirectory for intermediate artifacts that are not part of the final Looker import.

#### Scenario: _working/dashboards_baseline/ present when dashboards exist
- **WHEN** `run_pipeline()` completes for a workbook with dashboards
- **THEN** `output_dir/_working/dashboards_baseline/` exists and contains one `.dashboard.lkml` file per dashboard

#### Scenario: _working/ not present when no dashboards
- **WHEN** `run_pipeline()` completes for a workbook with no dashboards
- **THEN** no `_working/` directory exists in the output

### Requirement: build_result includes dashboard artifacts in lkml_artifacts

The `build_result()` function SHALL include `.dashboard.lkml` files from `generated_artifacts` in the `lkml_artifacts` dict passed to `write_run_artifacts`.

#### Scenario: Dashboard files appear in lkml_artifacts
- **WHEN** `build_result()` processes a final state containing dashboard artifacts
- **THEN** the returned `MigrationRunResult.lkml_artifacts` contains entries for each `.dashboard.lkml` file

### Requirement: Migration report counts dashboard artifacts

The migration report SHALL include dashboard file counts alongside view and model counts.

#### Scenario: Report includes dashboard count
- **WHEN** a migration produces 3 dashboard files
- **THEN** the migration report includes a line indicating 3 dashboards were generated
