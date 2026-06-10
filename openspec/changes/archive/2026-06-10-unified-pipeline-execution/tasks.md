## 1. Tests for pipeline-runner (RED)

- [x] 1.1 Write `tests/unit/test_pipeline_runner.py`: test `run_pipeline()` with a stubbed graph writes `.running` before execution — `src/tableau_migrate/pipeline.py`
- [x] 1.2 Write test: `run_pipeline()` success path writes `.complete`, removes `.running`, returns `final_state` — `src/tableau_migrate/pipeline.py`
- [x] 1.3 Write test: `run_pipeline()` failure path writes `.failed`, removes `.running`, re-raises — `src/tableau_migrate/pipeline.py`
- [x] 1.4 Write test: `run_pipeline()` auto-generates a UUID run_id when none supplied — `src/tableau_migrate/pipeline.py`
- [x] 1.5 Write test: `run_pipeline()` uses caller-supplied run_id — `src/tableau_migrate/pipeline.py`
- [x] 1.6 Write test: `initial_state` built by `run_pipeline()` contains all required graph keys — `src/tableau_migrate/pipeline.py`
- [x] 1.7 Write test: `run_pipeline(stop_after="analyze")` injects `state["config"]["stop_after"] == "analyze"` — `src/tableau_migrate/pipeline.py`
- [x] 1.8 Write test: `events.jsonl` contains a `run_start` and `run_end` event after `run_pipeline()` completes — `src/tableau_migrate/pipeline.py`
- [x] 1.9 Write test: each streamed node chunk is emitted as a `node` event via `RunLogger` — `src/tableau_migrate/pipeline.py`
- [x] 1.10 Write test: `final_state` is the accumulated merge of all streamed node outputs — `src/tableau_migrate/pipeline.py`

## 2. Implement pipeline.py (GREEN)

- [x] 2.1 Create `src/tableau_migrate/pipeline.py` with `run_pipeline()` signature and all required imports
- [x] 2.2 Implement `_build_initial_state()` private helper inside `pipeline.py`
- [x] 2.3 Implement status marker file writes (`.running` before, `.complete`/`.failed` after) inside `run_pipeline()`
- [x] 2.4 Implement `RunLogger` creation and `run_start` event emission inside `run_pipeline()`
- [x] 2.5 Implement `graph.stream()` loop with per-node `RunLogger.emit()` and `final_state` accumulation
- [x] 2.6 Move `build_result()` from `cli.py` into `pipeline.py`
- [x] 2.7 Implement `write_run_artifacts` + `run_end` event emission at end of `run_pipeline()`
- [x] 2.8 Run tests from task group 1 — all must pass

## 3. Refactor cli.py (RED → GREEN)

- [x] 3.1 Write test: `migrate` command calls `run_pipeline` with correct `input_path`, `output_dir`, `mode` — `src/tableau_migrate/cli.py`
- [x] 3.2 Write test: `analyze` command calls `run_pipeline` with `stop_after="analyze"` — `src/tableau_migrate/cli.py`
- [x] 3.3 Write test: `migrate` command accepts a directory as `input_path` — `src/tableau_migrate/cli.py`
- [x] 3.4 Write test: `migrate --debug` configures `logging.DEBUG` on `tableau_migrate.agent` before `run_pipeline()` is called — `src/tableau_migrate/cli.py`
- [x] 3.5 Write test: `analyze --debug` does the same — `src/tableau_migrate/cli.py`
- [x] 3.6 Simplify `cli.py:migrate()` to call `run_pipeline()` — remove `initial_state` construction, `graph.invoke`, `build_result`, `write_run_artifacts`, `RunLogger`, `_emit_run_end`; keep `--debug` logging setup before the `run_pipeline()` call
- [x] 3.7 Simplify `cli.py:analyze()` to call `run_pipeline(stop_after="analyze")` — same removals; keep `--debug` logging setup
- [x] 3.8 Remove `build_result` from `cli.py`; update import to `from tableau_migrate.pipeline import run_pipeline`
- [x] 3.9 Run all cli tests — all must pass

## 4. Refactor api/routes/migrations.py (RED → GREEN)

- [x] 4.1 Write test: `upload_migration` schedules `run_pipeline` as background task with correct args — `src/tableau_migrate/api/routes/migrations.py`
- [x] 4.2 Write test: no `_write_event` or `_start_migration_background` symbol in migrations module — `src/tableau_migrate/api/routes/migrations.py`
- [x] 4.3 Delete `_start_migration_background()` and `_write_event()` closure from `migrations.py`
- [x] 4.4 Replace background task call with `run_pipeline(input_path=input_dir, output_dir=run_dir, run_id=run_id)` via `asyncio.to_thread`
- [x] 4.5 Remove `from tableau_migrate.cli import build_result` import from `migrations.py`
- [x] 4.6 Run all API route tests — all must pass

## 5. Integration verification

- [x] 5.1 Run full unit test suite — `pytest tests/unit/ -m unit` — zero failures
- [x] 5.2 Verify no remaining references to `build_result` in `cli.py` or `migrations.py` — `grep -r "from tableau_migrate.cli import" src/`
- [x] 5.3 Verify no `_start_migration_background` or `_write_event` symbols remain — `grep -r "_start_migration_background\|_write_event" src/`
- [x] 5.4 Smoke-test CLI path: `tableau-migrate migrate <test.twb> --output /tmp/test-run` — verify `.complete` marker and `events.jsonl` are written (manual, requires LLM)
- [x] 5.5 Smoke-test API path: start server and upload a `.twb` via the webapp — verify same artifacts and events are produced (manual, requires running server)
