## Context

The migration pipeline has a validate→generate retry loop (max 2 retries). Dashboard `.dashboard.lkml` files are generated in `run_generate_phase` via:

1. **Deterministic baseline**: `render_dashboard()` uses `_MARK_TYPE_MAP` to map Tableau mark types to Looker viz types.
2. **LLM enrichment**: A ReAct loop enriches the baseline with titles, descriptions, and `listen:` blocks.
3. **Validation**: `validate_lookml_syntax()` checks all artifacts including dashboards.

Current failures:
- The validator's `known_types` set has no dashboard viz types → every `type: looker_bar` etc. is flagged.
- Two mappings are wrong: `text → looker_single_value` (should be `single_value`) and `map → looker_geo` (should be `looker_map`).
- On retry, the dashboard enrichment gets identical input (no feedback injected) → identical output → wasted tokens.

## Goals / Non-Goals

**Goals:**
- Dashboard `.dashboard.lkml` files pass validation on first attempt (no false positives).
- Two incorrect type mappings corrected per Looker docs.
- Dashboard retry eliminated — reuse first-pass artifacts on refinement.
- Enrichment prompt updated so LLM can correct types if needed (defensive).

**Non-Goals:**
- Rewriting the validator to be file-type-aware (structural refactor) — we just expand `known_types`.
- Adding refinement feedback injection for dashboards — the retry is skipped entirely instead.
- Changing the graph topology or `MAX_REFINEMENT_RETRIES` constant.

## Decisions

### Decision 1: Expand `known_types` rather than skip validation for dashboards

**Choice**: Add dashboard visualization types (`looker_bar`, `looker_line`, `looker_area`, `looker_pie`, `looker_scatter`, `looker_grid`, `looker_column`, `looker_map`, `looker_geo_choropleth`, `looker_funnel`, `looker_waterfall`, `single_value`, `text`, `button`, `table`, `looker_single_record`, `looker_timeline`, `looker_boxplot`, `looker_google_map`) to the existing `known_types` set in `validate_lookml_syntax`.

**Alternative considered**: Split into `validate_view_syntax` and `validate_dashboard_syntax`. Rejected — more invasive, the regex-based check works fine for both once the type set is complete.

**Alternative considered**: Skip type checking entirely for `.dashboard.lkml` files. Rejected — we'd lose the ability to catch genuinely invalid types in dashboards.

### Decision 2: Skip dashboard re-enrichment on refinement passes

**Choice**: In `run_generate_phase`, when `refinement_count > 0`, check if dashboard artifacts already exist in the `artifacts` dict and skip the `render_dashboard()` + ReAct loop for those dashboards.

**Rationale**: The baseline is deterministic (identical each time), and `refinement_feedback` is not injected into `db_user_msg`. The LLM receives identical input → produces identical output. Skipping saves ~1 LLM call per dashboard per retry.

**Alternative considered**: Inject `refinement_feedback` into the dashboard enrichment prompt. Rejected — adds complexity and the feedback from the validator is about `type:` values which should be fixed deterministically, not by the LLM.

### Decision 3: Fix two mappings deterministically, update prompt defensively

**Choice**: Fix `_MARK_TYPE_MAP` values for `text` and `map`/`polygon`. Also update the `DASHBOARD_ENRICH_SYSTEM_PROMPT` example to use a correct type and remove `type` from the "do not change" list — so if any future baseline error slips through, the LLM (now grounded with the full LookML reference) can correct it.

```
Data flow (after fix):
                                                    
  Tableau XML                                       
      │                                             
      ▼                                             
  _MARK_TYPE_MAP ──── (corrected) ──── render_dashboard()
      │                                       │
      │                                       ▼
      │                               baseline .dashboard.lkml
      │                                       │
      │                                       ▼
      │                               LLM enrichment (+ reference)
      │                                       │
      │                                       ▼
      │                               enriched .dashboard.lkml
      │                                       │
      │                                       ▼
      │                               validate_lookml_syntax()
      │                               (expanded known_types ✓)
      │                                       │
      │                               pass ──►  done
      │                                       │
      │                               fail ──►  retry (views only,
      │                                         dashboards reused)
```

## Risks / Trade-offs

- **Risk**: Expanding `known_types` with viz types means the validator won't catch a misspelled viz type like `looker_bra`. → **Mitigation**: Acceptable — the set is explicit and any new types can be added. The alternative (no validation) is worse.
- **Risk**: Skipping dashboard retry means dashboard-specific validation errors can't self-heal. → **Mitigation**: Dashboard validation errors are now either false positives (fixed by expanding `known_types`) or genuine baseline bugs (must be fixed in code, not by LLM).
- **Trade-off**: Removing `type` from the "do not change" list gives the LLM freedom to alter viz types. → **Mitigation**: The LLM is grounded with the reference and the baseline types will be correct after the mapping fix. Low risk of the LLM changing correct types.
