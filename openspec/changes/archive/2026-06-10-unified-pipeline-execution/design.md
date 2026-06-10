## Context

Currently the migration pipeline is invoked from two separate code paths:

- `cli.py:migrate()` — builds `initial_state`, calls `graph.invoke()`, calls `build_result()` + `write_run_artifacts()`
- `api/routes/migrations.py:_start_migration_background()` — independently builds `initial_state`, calls `graph.stream()` via a local `_run()` closure with its own `_write_event()`, then imports `build_result` from `cli.py`

The two paths have silently diverged: different `config` keys, different invocation styles (`.invoke` vs `.stream`), no `RunLogger` in the API path, no status marker files from the CLI path. Any change to the pipeline state contract must be applied in two places.

## Goals / Non-Goals

**Goals:**
- Single `run_pipeline()` function that both CLI and API call
- One place to build `initial_state`
- `RunLogger` used in both paths; `events.jsonl` written consistently
- `.running`/`.complete`/`.failed` marker files written by `run_pipeline()` always
- `build_result()` lives in `pipeline.py`, not `cli.py`
- CLI accepts file OR folder as input (matching webapp behaviour)

**Non-Goals:**
- Changes to the LangGraph graph, phase nodes, or state schema
- Changes to the WebSocket tailing logic or frontend
- Changes to the `validate` or `serve` CLI commands
- Async execution model changes (API still runs pipeline in a thread)

## Decisions

### D1: New module `src/tableau_migrate/pipeline.py`

`run_pipeline()` is the single entry point. It does not belong in `cli.py` (CLI concerns) or `api/` (HTTP concerns) — it is pure pipeline orchestration.

Signature:
```python
def run_pipeline(
    input_path: Path,
    output_dir: Path,
    run_id: str | None = None,
    mode: str = "auto",
    stop_after: str | None = None,
    extra_config: dict | None = None,
) -> dict[str, Any]:
```

- `input_path` — file or folder; passed directly as `state["input_path"]`; `run_ingest_phase` already resolves both
- `run_id` — caller-supplied or generated internally with `uuid.uuid4()`
- `stop_after` — supports the CLI `analyze` command by injecting `{"stop_after": "analyze"}` into `state["config"]`
- `extra_config` — escape hatch for future per-call config (e.g. LLM override)

### D2: Use `graph.stream()` in both paths

The webapp already uses `.stream()` to write node events as they happen. The CLI currently uses `.invoke()`. Unifying on `.stream()` means the CLI also gets live event emission via `RunLogger` with no extra work.

### D3: `RunLogger` is the only event writer

The API's `_write_event()` closure is deleted. `RunLogger` already writes to `events.jsonl` and the WebSocket tails that file — no change to streaming behaviour.

### D4: `build_result()` moves to `pipeline.py`

It is called exclusively inside `run_pipeline()`. The existing import in `migrations.py` (`from tableau_migrate.cli import build_result`) is removed.

### D5: Status marker files written inside `run_pipeline()`

`.running` written before graph execution, `.complete` or `.failed` written after. Both CLI and webapp get consistent run lifecycle tracking.

## Data flow

```
CLI: migrate cmd                     API: upload_migration route
  input_path (file or folder)          saves files → run_dir/input/
  output_dir                           run_id, run_dir
        │                                      │
        └──────────────┬───────────────────────┘
                       ▼
              run_pipeline(input_path, output_dir, run_id, mode, ...)
                       │
                       ├─ write .running
                       ├─ RunLogger(run_id, output_dir) → events.jsonl
                       ├─ build_initial_state(...)
                       ├─ graph.stream(initial_state)
                       │     ├─ node event → RunLogger.emit()
                       │     ├─ node event → RunLogger.emit()
                       │     └─ ...
                       ├─ build_result(final_state, output_dir)
                       ├─ write_run_artifacts(result)
                       ├─ RunLogger.emit(run_end)
                       ├─ write .complete / .failed
                       └─ return final_state

WebSocket (unchanged):
  tails events.jsonl → streams to UI
```

## Risks / Trade-offs

- **`.invoke()` → `.stream()` for CLI** — `.stream()` returns chunks, not a final state dict directly. `run_pipeline()` must accumulate chunks to build `final_state`. This is a small but real change; existing CLI tests that assert on `final_state` need updating. → *Mitigation: tests are updated as part of TDD cycle.*
- **Circular import risk** — `pipeline.py` imports from `cli.py` today (via `build_result`). By moving `build_result` to `pipeline.py`, `cli.py` imports from `pipeline.py` instead — clean, no cycle.
- **`_start_migration_background` deletion** — the API route currently manages its own error handling and status files. Moving that into `run_pipeline()` must preserve the same `.failed` file write on exception. → *Mitigation: `run_pipeline()` wraps graph execution in try/finally.*
