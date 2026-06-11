## Why

The agent pipeline (the only production path, shared by CLI and webapp) generates `.view.lkml` and `.model.lkml` but silently drops Tableau dashboards. A complete `render_dashboard()` function exists in `lookml/dashboard.py` with full test coverage, but it's only called by `lookml/writer.py` — which is dead code that nothing invokes. This means every migration run loses dashboard layout, viz types, and worksheet-to-field mappings. The deterministic renderer also caps what's possible: no enriched titles, no filter/listen inference, no dashboard-level descriptions.

## What Changes

- Wire dashboard LookML generation into `run_generate_phase` so every migration produces `.dashboard.lkml` files alongside views and models.
- Add LLM enrichment for dashboard elements: improved titles, descriptions, and inferred filter/listen blocks.
- Write deterministic baseline dashboards to `_working/dashboards_baseline/` as intermediate artifacts (not part of the final Looker import), enabling before/after diffing and fallback.
- Write LLM-enriched dashboards to `lookml/dashboards/` as final output.
- Include `.dashboard.lkml` files in the validation phase.
- Remove dead `lookml/writer.py` orchestrator to eliminate the appearance of a second pipeline.
- Add a `generate` system prompt section for dashboard enrichment.

## Non-goals

- Dashboard generation for views-only (no worksheets/dashboards in inventory) — these runs produce no dashboards today and that's correct.
- LLM enrichment of view baselines — views keep their current generation flow.
- Looker dashboard features with no Tableau equivalent (e.g., merge results, custom themes) — out of scope.

## Capabilities

### New Capabilities

- `dashboard-llm-enrichment`: LLM enrichment of deterministic dashboard baselines — improved titles, element descriptions, and inferred filter/listen blocks.
- `dashboard-working-artifacts`: Intermediate working-file output for deterministic dashboard baselines, written to `_working/dashboards_baseline/` for diffing and audit.

### Modified Capabilities

- `dashboard-lookml-rendering`: Requirements change from "deterministic and LLM-free" to "deterministic baseline + LLM enrichment". The baseline renderer stays deterministic; enrichment is a new layer on top.
- `llm-lookml-generation`: The generate phase now also produces `.dashboard.lkml` files, not just views and models.
- `pipeline-runner`: Output directory structure adds `_working/dashboards_baseline/` and `lookml/dashboards/`.

## Impact

- **`agent/phases.py`** — `run_generate_phase` extended to deserialize `NormalizedSemanticLayer` from state, call `render_dashboard()` for baselines, run LLM enrichment, and write both working and final dashboard artifacts.
- **`agent/prompts.py`** — new system prompt section for dashboard enrichment.
- **`agent/mcp.py`** — generate tools may need a dashboard-write closure.
- **`lookml/dashboard.py`** — no changes to the renderer itself; it's already correct.
- **`lookml/writer.py`** — deleted (dead code).
- **`pipeline.py`** — `build_result()` and `_extract_lkml_artifacts()` updated to include dashboard files.
- **`reporting/writers.py`** — migration report updated to count dashboard artifacts.
- **Validation** — `.dashboard.lkml` files pass through `validate_lookml_syntax`.
- **Tests** — new unit tests for dashboard enrichment; existing `test_dashboard_renderer.py` and `test_dashboard_integration.py` remain unchanged.
- **Output directory** — new `_working/dashboards_baseline/` and `lookml/dashboards/` directories.
