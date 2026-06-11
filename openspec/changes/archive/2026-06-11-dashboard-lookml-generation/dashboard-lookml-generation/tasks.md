## 1. Dashboard Enrichment Prompt

- [x] 1.1 Write tests for `get_system_prompt("generate_dashboard")` returning the new prompt (`tests/unit/test_dashboard_generate_phase.py`)
- [x] 1.2 Add `DASHBOARD_ENRICH_SYSTEM_PROMPT` constant and register it in `_PHASE_PROMPTS` (`src/tableau_migrate/agent/prompts.py`)

## 2. Wire Deterministic Dashboard Baselines into Generate Phase

- [x] 2.1 Write tests: when `state["normalized_model"]` contains dashboards, `run_generate_phase` calls `render_dashboard()` per dashboard and writes baselines to `_working/dashboards_baseline/` (`tests/unit/test_dashboard_generate_phase.py`)
- [x] 2.2 Write tests: baseline files are NOT added to `generated_artifacts`; no baselines written when no dashboards exist
- [x] 2.3 Implement: in `run_generate_phase`, deserialize `NormalizedSemanticLayer` from `state["normalized_model"]`, call `render_dashboard()` per dashboard, write baselines to `output_dir/_working/dashboards_baseline/<name>.dashboard.lkml` (`src/tableau_migrate/agent/phases.py`)

## 3. LLM Enrichment of Dashboard Baselines

- [x] 3.1 Write tests: ReAct loop called per dashboard with `generate_dashboard` prompt, baseline content, and semantic model context; enriched content written to `lookml/dashboards/` and added to `generated_artifacts` (`tests/unit/test_dashboard_generate_phase.py`)
- [x] 3.2 Write tests: on LLM failure or invalid output, baseline content is used as final output and warning logged
- [x] 3.3 Write tests: a `ReasoningRecord` is appended per dashboard enrichment
- [x] 3.4 Implement: add dashboard enrichment ReAct loop in `run_generate_phase` — pass baseline content + semantic model to LLM, write enriched result to `lookml/dashboards/`, fallback to baseline on failure, append reasoning record (`src/tableau_migrate/agent/phases.py`)

## 4. Validation and Reporting

- [x] 4.1 Write tests: `.dashboard.lkml` files in `generated_artifacts` are validated by `run_validate_phase` (`tests/unit/test_dashboard_generate_phase.py`)
- [x] 4.2 Write tests: `build_result()` includes dashboard files in `lkml_artifacts` (`tests/unit/test_dashboard_generate_phase.py`)
- [x] 4.3 Write tests: migration report counts dashboard artifacts (`tests/unit/test_reporting.py`)
- [x] 4.4 Update `build_result()` and reporting to count/display dashboard artifacts (`src/tableau_migrate/reporting/writers.py`)

## 5. Remove Dead Code

- [x] 5.1 Identify all imports and test references to `lookml/writer.py`
- [x] 5.2 Update tests to import `render_view` from `lookml/renderer.py`, `render_dashboard` from `lookml/dashboard.py`, `render_model` from `lookml/renderer.py` directly
- [x] 5.3 Delete `src/tableau_migrate/lookml/writer.py`
- [x] 5.4 Verify no remaining references to `writer.py` and all tests pass (1386 passed)

## 6. Integration Verification

- [ ] 6.1 Run the `dashboard_test.twb` stress test through the pipeline and verify `lookml/dashboards/` contains enriched `.dashboard.lkml` files and `_working/dashboards_baseline/` contains deterministic baselines
- [ ] 6.2 Verify diff between baseline and enriched dashboards shows meaningful LLM improvements
- [ ] 6.3 Run full test suite (`pytest tests/unit/ -x`) to confirm no regressions
