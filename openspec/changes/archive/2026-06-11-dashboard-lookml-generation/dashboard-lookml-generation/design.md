## Context

The agent pipeline (`ingest → analyze → decide → generate → validate`) produces `.view.lkml` and `.model.lkml` files but not `.dashboard.lkml` files. A complete deterministic dashboard renderer already exists at `lookml/dashboard.py` with full test coverage, but it's only imported by `lookml/writer.py` — an orchestrator that nothing calls (dead code).

The ingest phase already normalizes dashboards and worksheets into `NormalizedSemanticLayer` and serializes them to `state["normalized_model"]`. The data is there; it's just never read back by subsequent phases.

Meanwhile `lookml/writer.py` creates the illusion of a second pipeline path, which is confusing even though it's never executed.

## Goals / Non-Goals

**Goals:**
- Dashboard `.dashboard.lkml` files produced by every migration run that has dashboards
- Deterministic baseline saved to `_working/dashboards_baseline/` for audit/diff
- LLM-enriched version saved to `lookml/dashboards/` as the final output
- Dashboard files included in validation
- Dead `writer.py` removed
- Consistent behavior between CLI and webapp (already true, just dashboards missing)

**Non-Goals:**
- Changing the view generation flow
- Saving view baselines to `_working/`
- Generating Looker-specific features without Tableau equivalents (merge results, custom themes)
- Modifying the LangGraph node topology (no new graph nodes)

## Decisions

### 1. Dashboard generation lives inside `run_generate_phase`, not a new graph node

**Rationale:** Dashboard rendering is a generation concern. Adding a new LangGraph node would increase graph complexity for something that logically belongs alongside view and model generation. The generate phase already loops over views then renders a model; dashboards are the next step in that sequence.

**Alternative considered:** New `run_dashboard_phase` graph node between generate and validate. Rejected because it adds graph routing complexity for no architectural benefit — dashboards don't need their own state management or conditional edges.

```
run_generate_phase:
  ┌─────────────────────────────────────────────────────────┐
  │  for view in views:                                     │
  │    LLM ReAct loop → write .view.lkml           (today)  │
  │                                                         │
  │  render_model_content() → write .model.lkml    (today)  │
  │                                                         │
  │  for dashboard in dashboards:                  (NEW)     │
  │    1. render_dashboard() → baseline                      │
  │    2. write baseline → _working/dashboards_baseline/     │
  │    3. LLM ReAct loop → enrich baseline                   │
  │    4. write enriched → lookml/dashboards/                │
  │    5. append reasoning record                            │
  └─────────────────────────────────────────────────────────┘
```

### 2. Deserialize NormalizedSemanticLayer from `state["normalized_model"]`

The ingest phase already serializes the full `NormalizedSemanticLayer` (including dashboards and worksheets) to `state["normalized_model"]` as JSON. The generate phase will deserialize it to access `normalized.dashboards` and `normalized.worksheets`.

**Rationale:** Reuses existing state data without adding new state keys or modifying ingest.

**Alternative considered:** Pass dashboards/worksheets through `semantic_model` dict. Rejected because the analyze phase only outputs views/relationships/warnings — changing its contract would be a larger refactor for no benefit.

### 3. Baseline written to `_working/dashboards_baseline/`, enriched to `lookml/dashboards/`

```
output_dir/
├── lookml/
│   ├── views/          (existing)
│   ├── models/         (existing — migrated.model.lkml also at root for compat)
│   └── dashboards/     (NEW — LLM-enriched, final output)
├── _working/
│   └── dashboards_baseline/  (NEW — deterministic, not for Looker import)
```

**Rationale:** Clear separation between importable output (`lookml/`) and intermediate artifacts (`_working/`). The `_working/` prefix signals "not part of the deliverable" and won't confuse Looker import tools. Baseline is always available for diffing and fallback.

### 4. LLM enrichment via a new `generate_dashboard` system prompt section

A new prompt constant `DASHBOARD_ENRICH_SYSTEM_PROMPT` will instruct the LLM to improve a deterministic dashboard baseline. The enrichment ReAct loop reuses the existing `_run_react_loop` machinery and the same `write_lookml_file` closure tool.

The LLM receives:
- The deterministic baseline content
- The NormalizedDashboard metadata (worksheet names, mark types)
- The enriched semantic model (view/field names, descriptions)

The LLM enriches:
- Element titles (more descriptive, business-context-aware)
- Dashboard-level description
- Element descriptions
- Filter/listen blocks where Tableau dashboard filter actions can be inferred

**Fallback:** If the LLM produces invalid LookML or the ReAct loop fails, the deterministic baseline is used as the final output (same pattern as analyze phase baseline fallback).

### 5. Delete `lookml/writer.py`

**Rationale:** `write_lookml_project()` is dead code. Its only callers are tests. The renderers it imports (`render_view`, `render_dashboard`) remain in their own modules and are directly imported where needed.

**Migration:** Update any tests that import from `writer.py` to import from `renderer.py` / `dashboard.py` directly.

### 6. Dashboard artifacts included in `generated_artifacts` state dict

Dashboard `.dashboard.lkml` files are added to the `artifacts` dict inside `run_generate_phase` using the same `{abs_path: content}` pattern as views. This means:
- `run_validate_phase` automatically validates them (it iterates all artifacts)
- `build_result()` in `pipeline.py` automatically picks them up via `_extract_lkml_artifacts`
- No changes needed to the validation or reporting phases

## Risks / Trade-offs

**[LLM enrichment adds latency]** → One ReAct loop per dashboard adds ~5-15s per dashboard. Acceptable for a migration tool; dashboards are typically few (1-5 per workbook). The baseline is already written before the LLM loop starts, so even on timeout the output is usable.

**[Dashboard LookML syntax is YAML-like, not standard LookML]** → `validate_lookml_syntax` may not catch all dashboard-specific issues. Mitigation: the deterministic renderer already produces known-good structure; the LLM only adds/modifies within that structure.

**[Deleting writer.py breaks tests that import from it]** → Mitigation: update test imports in the same PR. The renderers themselves (`dashboard.py`, `renderer.py`) are untouched.

**[_working/ directory adds disk footprint]** → Negligible. Dashboard files are small (~1-5 KB each). The benefit for audit/diff outweighs the cost.

## Open Questions

- Should the model file (`migrated.model.lkml`) include `include: "/dashboards/*.dashboard.lkml"` for dashboard discoverability? Looker requires explicit includes for dashboards to appear in the UI.
