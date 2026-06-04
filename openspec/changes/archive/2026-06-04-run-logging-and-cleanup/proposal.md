# Run Logging & Old Runner Cleanup

## Problem

Every run of the migration agent is a black box. There is no structured record of:
- How long each phase took (latency)
- Which tools were called and how many times
- How long individual tool calls took
- How many ReAct iterations each LLM loop ran
- Token consumption broken down per phase and per datasource/view

Without this data, diagnosing slow runs, optimizing LLM usage, and comparing results across workbooks requires guessing.

Additionally, the codebase has two competing execution paths: the old deterministic `workflow/runner.py` and the new LangGraph `agent/graph.py`. The old runner is dead code and creates confusion about which path is canonical.

## Solution

1. **Run Logger** (`agent/logging.py`): A `RunLogger` class that emits structured JSONL events to `output_dir/logs/run_<run_id>.jsonl`. One file per run, append-friendly, machine-readable.

2. **Instrument `_run_react_loop`**: Add per-iteration and per-tool-call timing. Return richer data (iteration count, tool call list with durations). Emit `react_iter` events via the injected logger.

3. **Instrument phase nodes**: Each phase emits `phase_start` / `phase_end` events. Passes the logger into the react loop.

4. **Wire logger from CLI**: The `migrate` CLI command creates a `RunLogger` before invoking the graph and injects it via `state["config"]["run_logger"]`.

5. **Remove old runner**: Delete `workflow/runner.py` and its dependencies. Wire the CLI `migrate` command directly to `agent/graph.py`.

## Non-Goals

- Real-time streaming of log events to external systems
- Embeddings-based search over logs
- Log rotation or size management
- Changing the JSONL schema post-implementation (schema is intentionally minimal and append-stable)

## Log Format

JSONL — one JSON object per line at `output_dir/logs/run_<run_id>.jsonl`.

Event types (in chronological order per run):

| Event | Key fields |
|-------|-----------|
| `run_start` | `run_id`, `ts`, `input_path`, `output_dir`, `mode` |
| `phase_start` | `run_id`, `ts`, `phase` |
| `react_iter` | `run_id`, `ts`, `phase`, `context`, `iteration`, `tool_calls: [{name, duration_ms, success}]`, `token_usage` |
| `phase_end` | `run_id`, `ts`, `phase`, `duration_ms` |
| `run_end` | `run_id`, `ts`, `duration_ms`, `total_tokens`, `needs_refinement`, `refinement_count`, `validation_results`, `artifacts_written` |

## Injection Pattern

Consistent with the existing `state["config"]["llm"]` pattern:

```
state["config"]["run_logger"] = RunLogger(run_id, output_dir)
```

Logger is `None`-safe — all instrumented code checks `if logger:` before emitting.

## Files Changed

| File | Action |
|------|--------|
| `agent/logging.py` | Create |
| `agent/react.py` | Modify — add timing, logger param, richer return |
| `agent/phases.py` | Modify — emit phase events, pass logger to react loop |
| `cli.py` | Modify — create RunLogger, wire graph directly, remove old runner call |
| `workflow/runner.py` | Delete |
| `workflow/nodes.py` | Delete (if only used by old runner) |
| `workflow/state.py` | Delete (if only used by old runner) |
| `tests/unit/test_run_logging.py` | Create |
| `tests/unit/test_agent_react.py` | Modify — add timing assertions |
| `tests/unit/test_agent_phases.py` | Modify — add logger injection tests |
