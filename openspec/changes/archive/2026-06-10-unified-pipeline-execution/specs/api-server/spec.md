## MODIFIED Requirements

### Requirement: Upload endpoint triggers pipeline via run_pipeline
The `POST /api/migrations` endpoint SHALL delegate pipeline execution to `run_pipeline()` and SHALL NOT build `initial_state`, invoke the graph, or write event files directly.

#### Scenario: upload triggers run_pipeline in background
- **WHEN** a valid Tableau file is uploaded to `POST /api/migrations`
- **THEN** `run_pipeline(input_path=run_dir/input/, output_dir=run_dir, run_id=run_id)` is scheduled as a background task

#### Scenario: no _write_event closure in route
- **WHEN** the migrations route module is imported
- **THEN** there is no `_write_event` function or `_start_migration_background` function defined in it

## REMOVED Requirements

### Requirement: _start_migration_background manages pipeline execution
**Reason**: Replaced by `run_pipeline()` in `pipeline.py` which owns all pipeline execution concerns.
**Migration**: Route calls `run_pipeline()` directly via `asyncio.to_thread`.
