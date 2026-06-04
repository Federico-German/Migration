## Why

The codebase has two divergent code paths that should be one. `cli analyze` runs its own ingestion → normalization → semantic-graph pipeline, while `cli migrate` delegates to the LangGraph agent which uses a completely different ingestion → baseline → enrichment pipeline. Neither path calls `write_run_artifacts()`, so report files required by the `validation-framework` and `migration-reporting` specs are never written. The result: validation always fails for missing artifacts, E2E tests paper over the gap with loose assertions, and the two paths produce incompatible intermediate representations (`NormalizedWorkbook` vs `EnrichedSemanticModel`).

## What Changes

- **`cli analyze` stops using its own pipeline.** It will invoke the LangGraph graph (ingest + analyze phases only) instead of directly calling `load_workbook`, `extract_inventory`, `normalize_inventory`, and `build_graph`.
- **The agent ingest phase gains normalization and semantic graph building.** `run_ingest_phase` will call `normalize_inventory()` and `build_graph()` (semantic) after extracting the raw inventory, storing the results in `MigrationState`.
- **`build_deterministic_baseline` consumes `NormalizedDatasource` instead of raw inventory dicts.** The enriched model inherits stable IDs, snake_case names, and collision-resolved fields from the normalized foundation.
- **`MigrationState` gains `normalized_model` and `semantic_graph_json` fields.** These carry the normalization and graph outputs through the pipeline so they can be written as artifacts.
- **`write_run_artifacts()` is wired into both CLI commands after `graph.invoke`.** `cli migrate` writes all artifacts; `cli analyze` writes the analysis subset (JSON intermediates + reports, no LookML).
- **Dead code removed.** The global `_semantic_model_store` and the non-closure `read_semantic_model()` / `update_semantic_model()` in `agent/tools.py` are deleted. The direct import chain in `cli analyze` (`from tableau_migrate.ingestion...`, `from tableau_migrate.semantic...`) is removed.
- **E2E tests updated to assert on the unified artifact set.** Loose exit-code ranges tightened; artifact-existence checks match the `migration-reporting` spec.

## Capabilities

### New Capabilities

_(none — this change unifies existing capabilities, does not introduce new ones)_

### Modified Capabilities

- `cli`: The `analyze` subcommand changes from a standalone pipeline to a partial run of the agent graph. Behavioral contract (writes `inventory.json`, `normalized_semantic_model.json`, `semantic_graph.json`) is preserved, but the code path changes.
- `langgraph-agent`: `MigrationState` gains `normalized_model` and `semantic_graph_json` fields. The `ingest` phase adds normalization and semantic graph steps.
- `workflow-orchestration`: The ingest phase now includes normalization and graph-building as deterministic sub-steps.
- `migration-reporting`: `write_run_artifacts()` is actually called by both CLI commands, closing the gap where report artifacts were never produced.

## Impact

- **`src/tableau_migrate/cli.py`**: `analyze()` rewritten to use agent graph; `migrate()` gains `write_run_artifacts` call post-invoke.
- **`src/tableau_migrate/agent/phases.py`**: `run_ingest_phase` adds normalization + graph steps; `run_analyze_phase` consumes normalized datasources.
- **`src/tableau_migrate/agent/state.py`**: `MigrationState` TypedDict gains two fields.
- **`src/tableau_migrate/agent/baseline.py`**: Input changes from raw dict to `NormalizedDatasource`.
- **`src/tableau_migrate/agent/tools.py`**: Global `_semantic_model_store` and associated functions removed.
- **`tests/unit/test_cli.py`**, **`tests/unit/test_cli_agent.py`**, **`tests/integration/test_e2e.py`**: Updated to reflect unified path and tighter artifact assertions.
- **No new dependencies.** All modules already exist; this is a wiring change.
