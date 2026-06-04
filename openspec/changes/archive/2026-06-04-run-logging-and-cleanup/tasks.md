# Tasks: Run Logging & Old Runner Cleanup

TDD is mandatory. Every task follows RED → GREEN → REFACTOR.
Tests are written first and must fail before implementation begins.

---

## Task 1 — `RunLogger` class (RED → GREEN)

**File**: `src/tableau_migrate/agent/logging.py` (new)
**Test file**: `tests/unit/test_run_logging.py` (new)

### 1.1 RED — write failing tests

Tests must cover:

- `RunLogger(run_id, output_dir)` creates the log directory on first `emit()`
- `emit({"event": "run_start", ...})` writes exactly one line to the JSONL file
- Two `emit()` calls produce two lines, each parseable as JSON
- Each emitted line contains `run_id` automatically injected by the logger
- `emit()` with `ts` already in the event does not double-stamp it
- Log file path is `output_dir/logs/run_<run_id>.jsonl`
- `RunLogger` is `None`-safe: all instrumented callers can do `if logger: logger.emit(...)` without AttributeError

All tests must **fail** before moving to 1.2.

### 1.2 GREEN — implement `RunLogger`

`RunLogger`:
- `__init__(self, run_id: str, output_dir: str | Path)`
- `emit(self, event: dict) -> None` — adds `run_id` and `ts` (UTC ISO-8601) if absent, serializes to JSON, appends one line + newline
- Log file: `output_dir / "logs" / f"run_{run_id}.jsonl"` — parent dir created on first write
- Thread-safety: not required (single-threaded runner)

### 1.3 REFACTOR

- Extract `_log_path` property
- Ensure `emit()` is O(1) per call (open-append-close, no full-file read)

---

## Task 2 — Extend `_run_react_loop` with timing and logger (RED → GREEN)

**File**: `src/tableau_migrate/agent/react.py`
**Test file**: `tests/unit/test_react_loop.py` (extend existing)

### 2.1 RED — write failing tests

New tests to add to `test_react_loop.py`:

- `result["iterations"]` is an `int` equal to the number of LLM calls made
- `result["tool_calls"]` is a list of dicts; each dict has `name` (str) and `duration_ms` (int ≥ 0)
- When no tool calls, `result["tool_calls"]` is `[]`
- When two tools are called across iterations, `result["tool_calls"]` has two entries
- `logger` kwarg accepted; when provided, one `react_iter` event emitted per iteration
- `react_iter` event has fields: `phase`, `context`, `iteration`, `tool_calls`, `token_usage`
- When `logger=None`, no error raised (None-safe)

All new tests must **fail** before moving to 2.2.

### 2.2 GREEN — extend `_run_react_loop`

Signature change:

```python
def _run_react_loop(
    llm,
    tools,
    system_prompt,
    user_message,
    max_iterations=10,
    logger=None,       # NEW — RunLogger or None
    phase="",          # NEW — for react_iter event
    context="",        # NEW — datasource/view name for react_iter event
) -> dict:
```

Return dict gains:
- `"iterations": int` — count of LLM calls made
- `"tool_calls": list[dict]` — `[{"name": str, "duration_ms": int, "success": bool}]` across all iterations

Per iteration, before returning:
- Time each tool call with `time.perf_counter()`
- If `logger` is not None, emit one `react_iter` event:
  ```json
  {
    "event": "react_iter",
    "phase": "<phase>",
    "context": "<context>",
    "iteration": <n>,
    "tool_calls": [{"name": "...", "duration_ms": 123, "success": true}],
    "token_usage": {"input_tokens": ..., "output_tokens": ..., "total_tokens": ...}
  }
  ```

### 2.3 REFACTOR

- Keep `_time_tool_call()` as a private helper if it reduces duplication
- Existing tests must still pass (return dict is additive, not breaking)

---

## Task 3 — Instrument phase nodes (RED → GREEN)

**File**: `src/tableau_migrate/agent/phases.py`
**Test file**: `tests/unit/test_analyze_phase.py`, `tests/unit/test_generate_phase.py` (extend existing)

### 3.1 RED — write failing tests

New tests (use a spy/mock `RunLogger`):

- `run_ingest_phase` emits `phase_start` then `phase_end` when logger present
- `phase_end` event has `duration_ms` as int ≥ 0
- `run_analyze_phase` passes `logger`, `phase="analyze"`, `context=ds_name` into `_run_react_loop`
- `run_generate_phase` passes `logger`, `phase="generate"`, `context=view_name` into `_run_react_loop`
- `run_validate_phase` emits `phase_start` and `phase_end` with `files_checked` and `errors_found` on `phase_end`
- All phases are `None`-safe when no logger in config (existing tests continue to pass)

All new tests must **fail** before moving to 3.2.

### 3.2 GREEN — instrument phases

Pattern for every phase:

```python
logger = state.get("config", {}).get("run_logger")
t0 = time.perf_counter()
if logger:
    logger.emit({"event": "phase_start", "phase": "<name>"})

# ... existing phase logic ...

duration_ms = int((time.perf_counter() - t0) * 1000)
if logger:
    logger.emit({"event": "phase_end", "phase": "<name>", "duration_ms": duration_ms})
```

Pass `logger`, `phase`, and `context` into every `_run_react_loop` call.

`run_validate_phase` `phase_end` adds:
- `files_checked: int`
- `errors_found: int`

### 3.3 REFACTOR

- Extract `_phase_timer(state, phase_name)` context manager if used in ≥ 2 phases

---

## Task 4 — Wire `RunLogger` from CLI and migrate to LangGraph runner (RED → GREEN)

**File**: `src/tableau_migrate/cli.py`
**Test file**: `tests/unit/test_cli_agent.py` (extend existing)

### 4.1 RED — write failing tests

New tests:

- `migrate` command creates `output_dir/logs/` directory after a run
- At least one `.jsonl` file exists in `output_dir/logs/` after a run
- The JSONL file contains a line with `"event": "run_start"`
- The JSONL file contains a line with `"event": "run_end"`
- `run_end` event has `duration_ms`, `needs_refinement`, `refinement_count`, `validation_results`, `artifacts_written`
- `migrate` command invokes the LangGraph graph (not `run_workflow` from `workflow/runner`)

All new tests must **fail** before moving to 4.2.

### 4.2 GREEN — wire logger and graph in CLI

In the `migrate` command:

1. Generate `run_id = str(uuid.uuid4())`
2. Create `run_logger = RunLogger(run_id, output_dir)`
3. Emit `run_start` event: `run_id`, `input_path`, `output_dir`, `mode`
4. Build the LangGraph graph via `build_graph()`
5. Inject `run_logger` into initial state:
   ```python
   initial_state = {
       "input_path": str(effective_input_path),
       "output_dir": str(output),
       "mode": mode,
       "config": {"run_logger": run_logger},
       ...
   }
   ```
6. Invoke the graph: `final_state = graph.invoke(initial_state)`
7. Emit `run_end` event with:
   - `duration_ms` (total wall time)
   - `total_tokens` (sum from `reasoning_log`)
   - `needs_refinement` from final state
   - `refinement_count` from final state
   - `validation_results` from final state (inline)
   - `artifacts_written` — list of keys from `generated_artifacts`

Remove the call to `run_workflow()` from `workflow/runner`.

### 4.3 REFACTOR

- Extract `_emit_run_end(logger, final_state, duration_ms)` helper
- Extract `_sum_tokens(reasoning_log)` helper

---

## Task 5 — Delete old runner and its tests (cleanup)

**Files to delete**:
- `src/tableau_migrate/workflow/runner.py`
- `src/tableau_migrate/workflow/nodes.py`
- `src/tableau_migrate/workflow/state.py`
- `src/tableau_migrate/workflow/__init__.py`
- `tests/unit/test_workflow.py`

**Steps**:

1. Confirm no remaining imports of `workflow.runner`, `workflow.nodes`, `workflow.state` outside of `test_workflow.py` and `cli.py`
2. After Task 4 is complete and CLI uses graph directly, delete all five files above
3. Run the full test suite — no failures introduced by deletion
4. Remove `workflow/` directory entirely if empty

**Grep to verify before deletion**:
```
grep -r "workflow.runner\|workflow.nodes\|workflow.state" src/ tests/
```
Only `test_workflow.py` and the old `cli.py` import should appear. Both are being removed.

---

## Task 6 — Integration verification

**Test file**: `tests/integration/test_agent_e2e.py` (extend existing)

### 6.1 End-to-end log file test

With a real `.twb` fixture (mocked LLM):
- After graph invocation, `output_dir/logs/` contains exactly one `.jsonl` file
- File contains `run_start`, at least one `phase_start`/`phase_end` pair, and `run_end`
- `run_end` event is valid JSON with all required fields
- All lines parse as valid JSON (no truncation, no malformed lines)

### 6.2 Token accumulation test

- `run_end.total_tokens` equals the sum of all `token_usage.total_tokens` from `react_iter` events in the same file

### 6.3 Old runner is gone

- `from tableau_migrate.workflow.runner import run_workflow` raises `ImportError`
- `from tableau_migrate.workflow.nodes import node_load_input` raises `ImportError`

---

## Completion Checklist

- [x] Task 1: `RunLogger` — tests written RED, implementation GREEN, refactored
- [x] Task 2: `_run_react_loop` extended — tests written RED, implementation GREEN, refactored
- [x] Task 3: Phases instrumented — tests written RED, implementation GREEN, refactored
- [x] Task 4: CLI wired — tests written RED, implementation GREEN, refactored
- [x] Task 5: Old runner deleted, test suite clean
- [x] Task 6: Integration tests passing
- [x] Full suite: `pytest tests/` passes with no skips or failures introduced by this change
