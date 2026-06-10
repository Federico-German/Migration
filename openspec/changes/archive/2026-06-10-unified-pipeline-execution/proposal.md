## Why

The CLI and the webapp execute the migration pipeline through two separate, independently maintained code paths. When the pipeline changes — new state fields, different invocation patterns, updated logging — both paths must be updated manually. This inevitably causes them to drift, producing subtly different behaviour depending on how the tool is invoked.

## What Changes

- Introduce `src/tableau_migrate/pipeline.py` as the single execution entry point for the migration pipeline
- `run_pipeline()` owns: `initial_state` construction, `RunLogger` creation, `graph.stream()` invocation, status marker file writes, `build_result()` + `write_run_artifacts()`, and `run_end` event emission
- Move `build_result()` out of `cli.py` into `pipeline.py`
- CLI `migrate` and `analyze` commands become thin callers of `run_pipeline()`
- API `_start_migration_background()` and its `_write_event()` closure are deleted; the route calls `run_pipeline()` directly
- Both CLI and webapp accept: a `.twb`/`.twbx` file, a `.tds`/`.tdsx` file, or a folder containing any combination — the existing `scan_input_folder()` logic in `run_ingest_phase` already handles this
- Status marker files (`.running`, `.complete`, `.failed`) are written by `run_pipeline()` on every invocation (CLI and webapp)
- `RunLogger` is the only event channel; the webapp WebSocket continues to tail `events.jsonl` unchanged

## Capabilities

### New Capabilities

- `pipeline-runner`: Single `run_pipeline()` function that is the authoritative execution path for the migration pipeline, usable by both CLI and API callers

### Modified Capabilities

- `cli`: CLI commands become thin wrappers; `analyze` is kept as a flag (`stop_after="analyze"`) rather than a separate invocation path
- `api-server`: `_start_migration_background` is replaced by a direct call to `run_pipeline()`
- `workflow-orchestration`: `initial_state` construction and graph invocation now live exclusively in `pipeline.py`

## Impact

- `src/tableau_migrate/cli.py` — `migrate`, `analyze` simplified; `build_result` removed
- `src/tableau_migrate/api/routes/migrations.py` — `_start_migration_background` and `_write_event` removed
- `src/tableau_migrate/pipeline.py` — new module
- `tests/unit/` — new unit tests for `run_pipeline()` covering state construction, marker files, event emission
- No frontend changes; WebSocket tailing of `events.jsonl` is unchanged
- No changes to the LangGraph graph itself or any phase node
