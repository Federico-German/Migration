## MODIFIED Requirements

### Requirement: Dashboard generation is deterministic and LLM-free

The deterministic `render_dashboard()` function SHALL produce identical dashboard LookML output for identical input and SHALL NOT call any LLM provider. This deterministic output now serves as the **baseline** for LLM enrichment, rather than the final output. The baseline is written to `_working/dashboards_baseline/` and the LLM-enriched version is written to `dashboards/` (relative to `output_dir`, outside the `lookml/` tree). The `write_run_artifacts` step is responsible for placing the final copy under `lookml/dashboards/`.

#### Scenario: Identical input produces identical dashboard baseline
- **WHEN** the same `NormalizedSemanticLayer` is rendered twice
- **THEN** the resulting dashboard LookML baseline strings are byte-identical

#### Scenario: No LLM calls during deterministic baseline generation
- **WHEN** the `render_dashboard()` function executes
- **THEN** no LLM provider method is invoked

#### Scenario: Baseline is the input to LLM enrichment
- **WHEN** the generate phase processes a dashboard
- **THEN** the deterministic baseline content is passed to the LLM enrichment ReAct loop as the starting point

#### Scenario: Dashboard files are written outside the lookml tree during generation
- **WHEN** the generate phase writes an enriched (or fallback) dashboard file
- **THEN** the file path SHALL be `output_dir/dashboards/{name}.dashboard.lkml`, not under `output_dir/lookml/`

#### Scenario: No duplicate dashboard files in final output
- **WHEN** `write_run_artifacts` copies lkml artifacts into `output_dir/lookml/`
- **THEN** each dashboard file SHALL appear exactly once under `output_dir/lookml/dashboards/`
- **AND** no `output_dir/lookml/lookml/` directory SHALL exist

### Requirement: render_dashboard called from the agent pipeline generate phase

The `render_dashboard()` function in `lookml/dashboard.py` SHALL be called from `run_generate_phase` in `agent/phases.py` for each dashboard in the `NormalizedSemanticLayer`. The function is no longer only reachable via the dead `lookml/writer.py` orchestrator.

#### Scenario: Dashboards rendered when present in normalized model
- **WHEN** the `NormalizedSemanticLayer` deserialized from `state["normalized_model"]` contains dashboards
- **THEN** `render_dashboard()` is called once per dashboard

#### Scenario: No dashboard rendering when normalized model has no dashboards
- **WHEN** the `NormalizedSemanticLayer` has an empty `dashboards` list
- **THEN** `render_dashboard()` is not called and no dashboard files are produced

#### Scenario: Worksheets and datasources passed correctly to renderer
- **WHEN** `render_dashboard()` is called
- **THEN** it receives the `NormalizedWorksheet` list and `NormalizedDatasource` list from the deserialized `NormalizedSemanticLayer`

#### Scenario: Dashboard artifacts use output_dir/dashboards as generation directory
- **WHEN** `run_generate_phase` sets up the dashboard output directory
- **THEN** `dashboards_dir` SHALL be `Path(output_dir) / "dashboards"` (not `Path(output_dir) / "lookml" / "dashboards"`)
