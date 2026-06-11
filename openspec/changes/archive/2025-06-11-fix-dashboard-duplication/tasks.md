## 1. Red — Regression Test

- [x] 1.1 Add test in `tests/unit/test_dashboard_artifact_paths.py` that builds a minimal generate-phase state with one dashboard, runs the artifact extraction + write pipeline, and asserts each `.dashboard.lkml` key appears exactly once in the dict returned by `_extract_lkml_artifacts`. The test MUST fail against the current code (dashboards_dir inside `lookml/`).
- [x] 1.2 Add a second test that writes artifacts via `write_run_artifacts` into a temp dir, then asserts `rglob("*.lkml")` under `lookml/` returns no duplicate basenames and no `lookml/lookml/` path exists.

## 2. Green — Fix Dashboard Output Path

- [x] 2.1 In `src/tableau_migrate/agent/phases.py`, change `dashboards_dir` from `Path(output_dir) / "lookml" / "dashboards"` to `Path(output_dir) / "dashboards"` (~line 1239).
- [x] 2.2 Run the new tests from 1.1 and 1.2 and confirm they pass.

## 3. Refactor — Update Existing Tests

- [x] 3.1 Search `tests/` for any assertions referencing the old path `lookml/dashboards` as a generate-phase output dir and update them to `dashboards/`.
- [x] 3.2 Run the full unit test suite (`pytest tests/unit/ -x -q`) and confirm no regressions.
