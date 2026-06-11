## Why

Dashboard `.lkml` files appear twice in the LookML explorer sidebar. The generate phase writes dashboards directly into `output_dir/lookml/dashboards/`, but `write_run_artifacts` re-prefixes the already-relative `lookml/dashboards/…` key with another `lookml/`, producing a second copy at `output_dir/lookml/lookml/dashboards/…`. The API's `rglob("*.lkml")` scan returns both copies to the UI.

## What Changes

- Align dashboard output paths with the existing view pattern: generate dashboards to `output_dir/dashboards/` (outside the `lookml/` tree) so that `_extract_lkml_artifacts` produces keys like `dashboards/{name}.dashboard.lkml` and `write_run_artifacts` writes a single copy under `lookml/dashboards/`.
- Add a regression test confirming no duplicate `.lkml` keys are returned by the lookml API endpoint.

## Non-goals

- Changing the dashboard enrichment logic or LLM prompts.
- Restructuring view output paths (they already work correctly).

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `dashboard-lookml-rendering`: The output directory for generated dashboard files changes from `output_dir/lookml/dashboards/` to `output_dir/dashboards/` during the generate phase, eliminating double-nesting when `write_run_artifacts` copies them into `lookml/`.

## Impact

- `src/tableau_migrate/agent/phases.py` — `dashboards_dir` path changes in `run_generate_phase`
- `src/tableau_migrate/reporting/writers.py` — no changes needed (existing logic is correct once paths align)
- `src/tableau_migrate/pipeline.py` — `_extract_lkml_artifacts` may need no changes (verify)
- `tests/unit/` — new regression test for artifact key uniqueness
