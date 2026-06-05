## Context

The agent pipeline routes through three stages that each have a role in producing the final LookML for a parameter-only datasource:

```
NormalizedDatasource (all fields: is_parameter=True)
        │
        ▼
baseline.py::build_deterministic_baseline()
        │  emits: {"views": [{"sql_table_name": "parameters", "fields": [...]}]}
        │                       ↑ BUG: phantom table name
        ▼
phases.py::run_analyze_phase()
        │  EnrichedSemanticModel(**store_model) → Pydantic strips sql_table_name
        │  (ViewSchema has no sql_table_name field)
        │  model_dump() → {"name": "parameters", "fields": [...]}
        ▼
phases.py::run_generate_phase()
        │  json.dumps(view) passed to LLM
        │  GENERATE_SYSTEM_PROMPT template shows sql_table_name as mandatory
        ▼
LLM writes:
  view: parameters {
    sql_table_name: parameters ;;   -- phantom table
    measure: threshold { type: sum } -- wrong block type
  }
```

The deterministic renderer (`renderer.py::render_view`) already handles this correctly:

```python
all_params = all(f.is_parameter for f in ds.fields) if ds.fields else False
if not all_params:
    lines.append(f"  sql_table_name: {sql_table_name} ;;")
```

But `render_view` is never called in the agent pipeline.

## Goals / Non-Goals

**Goals:**
- Fix `baseline.py` to set `sql_table_name=None` for parameter-only datasources.
- Add `sql_table_name: Optional[str] = None` to `ViewSchema` so the contract is explicit.
- Add a prompt rule teaching the LLM the correct rendering for parameter-only views.
- Reproduce the bug with a failing test before any code changes.

**Non-Goals:**
- Moving `parameter:` blocks into consuming views (would require cross-datasource tracking — separate concern).
- Modifying `renderer.py` or `writer.py` (already correct).
- Changing the deterministic pipeline output path.

## Decisions

### D1: Mirror `renderer.py`'s `all_params` guard in `baseline.py`

**Decision:** In `build_deterministic_baseline()`, before building the view dict, check:

```python
all_params = bool(ds.fields) and all(f.is_parameter for f in ds.fields)
sql_table_name = None if all_params else _compute_sql_table_name(ds, view_name)
```

Set `sql_table_name=None` (not the datasource name) when the guard fires.

**Rationale:** Directly mirrors the already-correct renderer logic. A parameter-only datasource has no backing table — `None` is semantically correct and propagates the right signal downstream.

**Alternatives considered:**
- *Omit `sql_table_name` key entirely*: Makes the downstream dict format inconsistent and harder to validate with Pydantic. `None` is cleaner.
- *Fix only the prompt*: The LLM could still be confused by `"sql_table_name": "parameters"` in the baseline dict if the analyze phase falls back to the raw baseline. Defense-in-depth is better.

### D2: Add `sql_table_name: Optional[str] = None` to `ViewSchema`

**Decision:** Add the field to `ViewSchema` in `schemas.py` as an optional with default `None`.

**Rationale:** Without this, the baseline's `sql_table_name=None` is stripped by Pydantic when `EnrichedSemanticModel(**store_model)` is called in the analyze phase. The generate phase then has no signal. Adding it to the schema makes the contract explicit and ensures the absence of a backing table survives the analyze→generate boundary.

**Impact:** Backward-compatible — existing tests and fixtures don't set `sql_table_name`; they'll continue to get `None`.

### D3: Add an explicit parameter-only rule to `GENERATE_SYSTEM_PROMPT`

**Decision:** Add the following rule block to `GENERATE_SYSTEM_PROMPT` under a new `## Parameter-only views` section:

```
## Parameter-only views

If ALL fields in a view have `is_parameter: true`:
- OMIT `sql_table_name` entirely — Tableau parameters have no backing table.
- Render ONLY `parameter:` blocks — never `dimension:` or `measure:`.
- Use the LookML `parameter` block type with `type:`, `default_value:`, and
  `allowed_value:` sub-fields as appropriate.

Example:
```lookml
view: parameters {

  parameter: sales_threshold {
    label: "Sales Threshold"
    type: number
    default_value: "500"
  }
}
```
```

**Rationale:** Even with D1+D2 fixing the data, the LLM template example hardcodes `sql_table_name` as mandatory. Without an explicit rule, the LLM may still invent a table name or use wrong block types for fields it recognises as parameters. The rule is self-contained and doesn't require the LLM to do any reasoning — it's a pattern match.

### D4: Single regression test fixture (`workbook_with_parameters.twb`) is sufficient

**Decision:** Use the existing `workbook_with_parameters.twb` fixture. No new fixture needed.

**Rationale:** The fixture already contains a pure `Parameters` datasource with 4 parameters and no `<connection>` element — exactly the shape that triggers the bug. The bug is fully reproducible without `complex_superstore.twbx`.

## Risks / Trade-offs

- **`ViewSchema.sql_table_name` is now surfaced to the LLM** in the enriched model. The analyze-phase LLM could theoretically change it. This is acceptable — if the LLM overrides it correctly (e.g. sets a proper table name), that's fine; if it sets a phantom name, the generate-phase prompt rule will catch it.
- **Empty-field datasource edge case**: The `all_params` guard uses `bool(ds.fields) and all(...)`. If `ds.fields` is empty, `bool(ds.fields)` is `False`, so `sql_table_name` is set normally (not `None`). This is correct — an empty datasource should fall back to the datasource name.
