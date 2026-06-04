## 1. Extend MigrationState and Graph Edges

- [ ] 1.1 **Tests**: Add tests for `normalized_model` and `semantic_graph_json` fields in `MigrationState` — verify they exist, accept strings, and default to empty
- [ ] 1.2 **Implement**: Add `normalized_model: str` and `semantic_graph_json: str` fields to `MigrationState` in `agent/state.py`
- [ ] 1.3 **Tests**: Add tests for `stop_after` conditional edge — `stop_after="analyze"` routes analyze→END; absent `stop_after` routes analyze→generate
- [ ] 1.4 **Implement**: Add conditional edge from `analyze` in `agent/graph.py` that checks `state["config"].get("stop_after")` and routes to END or generate accordingly
- [ ] 1.5 **Update**: Update `cli.py` `migrate` initial state to include `normalized_model: ""` and `semantic_graph_json: ""`

## 2. Enrich Ingest Phase with Normalization + Graph

- [ ] 2.1 **Tests**: Add tests for `run_ingest_phase` returning `normalized_model` (valid JSON of NormalizedWorkbook) and `semantic_graph_json` (valid JSON with nodes/edges) alongside `raw_inventory`
- [ ] 2.2 **Implement**: In `agent/phases.py` `run_ingest_phase`, call `normalize_inventory(inventory)` and `build_graph(normalized)` after extraction; serialize results to state fields
- [ ] 2.3 **Tests**: Verify ingest phase produces matching datasource count in `raw_inventory` and `normalized_model`

## 3. Baseline Accepts NormalizedDatasource

- [ ] 3.1 **Tests**: Add tests for `build_deterministic_baseline(ds: NormalizedDatasource)` — verify it produces a valid EnrichedSemanticModel-compatible dict with stable normalized names, correct field count, and no re-normalization
- [ ] 3.2 **Implement**: Change `build_deterministic_baseline` signature from `ds_dict: dict` to `ds: NormalizedDatasource`; remove `_rehydrate_datasource` call and internal `resolve_collisions` (use pre-normalized names from `ds.fields`)
- [ ] 3.3 **Update**: Update `run_analyze_phase` to deserialize `normalized_model` from state, iterate `normalized.datasources`, and pass each `NormalizedDatasource` to baseline builder
- [ ] 3.4 **Tests**: Verify analyze phase with normalized input produces same field count and view names as before (regression)

## 4. Wire `write_run_artifacts` into CLI

- [ ] 4.1 **Tests**: Add test that `cli migrate` produces all 8 required artifacts from `REQUIRED_ARTIFACTS` list after a successful (mocked) graph run
- [ ] 4.2 **Tests**: Add test that `cli analyze` produces the 3 JSON intermediates plus report stubs after a successful (mocked) graph run
- [ ] 4.3 **Implement**: Create `build_result(final_state) -> MigrationRunResult` adapter function that maps graph state fields to `MigrationRunResult` attributes
- [ ] 4.4 **Implement**: Wire `write_run_artifacts(build_result(final_state))` into `cli.py` `migrate` after `graph.invoke`
- [ ] 4.5 **Implement**: Wire `write_run_artifacts(build_result(final_state))` into `cli.py` `analyze` after graph invocation with `stop_after="analyze"`

## 5. Unify CLI Analyze to Use Agent Graph

- [ ] 5.1 **Tests**: Add test that `cli analyze` invokes the agent graph (not `load_workbook`/`extract_inventory` directly)
- [ ] 5.2 **Implement**: Rewrite `cli.py` `analyze()` to build the LangGraph graph, invoke with `stop_after="analyze"`, and call `write_run_artifacts`
- [ ] 5.3 **Tests**: Verify `cli analyze` output files (`inventory.json`, `normalized_semantic_model.json`, `semantic_graph.json`) have identical content to the old direct-call path (regression)

## 6. Remove Dead Code

- [ ] 6.1 **Remove**: Delete global `_semantic_model_store` dict and non-closure `read_semantic_model()` / `update_semantic_model()` functions from `agent/tools.py`
- [ ] 6.2 **Remove**: Delete direct `from tableau_migrate.ingestion...` and `from tableau_migrate.semantic...` imports from `cli.py` `analyze()`
- [ ] 6.3 **Tests**: Verify no test imports or uses the removed global store functions

## 7. Update Tests for Unified Path

- [ ] 7.1 **Update**: Tighten `test_cli.py` assertions — `test_analyze_writes_json_intermediates` should also check for `reports/` directory; migrate tests should check for all 8 required artifacts
- [ ] 7.2 **Update**: Tighten `test_e2e.py` `test_auto_mode_is_deterministic` to assert required artifacts exist (not just JSON intermediates)
- [ ] 7.3 **Update**: Fix `test_e2e.py` `test_calculations_workbook_supported_in_lkml_unsupported_in_report` to verify `unsupported_features.md` is produced by the unified path
- [ ] 7.4 **Run**: Full test suite passes (`pytest -x`) with no regressions
