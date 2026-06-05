# fix-parameter-graph-edge-missing

## Problem

`build_graph()` silently drops the cross-datasource dependency edge when a calculated field's formula references a Tableau parameter by its **internal name** (e.g. `[Parameter 1]`) and the corresponding `NormalizedField` has `original_tableau_name=None`.

### Trigger conditions

All three must be true:

1. The formula uses the Tableau internal name `[Parameter 1]` (not the caption `[Sales Threshold]`).
2. The parameter's `NormalizedField.original_tableau_name` is `None` (not set).
3. The caption differs from the internal name (e.g. `label="Sales Threshold"`, `name="sales_threshold"`).

When this occurs the global index built in `build_graph()` contains keys for the caption and normalised name only — `"[Parameter 1]"` is never inserted — so the fallback lookup returns `None` and the edge is silently dropped.

### Why existing tests miss it

`_make_param_field()` in `test_parameter_graph.py` does not set `original_tableau_name`. The tests that pass use `referenced_fields=["[Sales Threshold]"]` (caption-based), which resolves via `field.label` and never exercises the `[Parameter 1]` path. The real pipeline always extracts the internal Tableau name from the formula XML, so the tests and production code are on different paths.

### Impact

Any lineage analysis on the semantic graph misses that `above_sales_threshold` (and any similarly structured calculated field) is parameter-driven. Downstream LookML generation and risk assessment that rely on graph traversal will produce incomplete results.

## Proposed change

**Component:** `semantic/graph.py` — `build_graph()`  
**Scope:** Targeted bug fix + two test additions. No new dependencies, no model changes.

### Fix

Make the global field index resilient to absent `original_tableau_name` by also inserting a bracket-wrapped version of `field.label` using the **exact original Tableau bracket format**. For parameters, additionally index every variant of the Tableau internal name pattern (`[Parameter N]`) via a deterministic label-to-bracket mapping — or, simpler and more general: if `original_tableau_name` is absent on a parameter field, the graph builder should still produce an edge if the ref matches any known alias.

The cleanest minimal fix: ensure the global index always includes `f"[{field.label}]"` *and* `f"[{field.name}]"` regardless of `original_tableau_name`, which it already does — the actual missing key is `original_tableau_name` itself. The fix is therefore to make `original_tableau_name` non-optional on parameter fields, enforced at the normalisation boundary, rather than relying on a conditional index entry.

Two complementary approaches (decision deferred to design):
- **Option A (defensive index):** Also index the raw bracket-name pattern for all parameter fields in `build_graph()` even when `original_tableau_name` is absent.
- **Option B (enforce at source):** Raise at normalisation time if a parameter field has no `original_tableau_name`; remove the `if field.original_tableau_name:` guard (always index it).

### Tests added

1. A unit test in `test_parameter_graph.py` using `referenced_fields=["[Parameter 1]"]` (internal name) with `original_tableau_name="[Parameter 1]"` — validates the real pipeline path is covered.
2. A unit test for the previously broken case: `referenced_fields=["[Parameter 1]"]` with `original_tableau_name=None` and a label-based fallback — confirms resilience when the field is created without `original_tableau_name`.

## Non-goals

- Changing the `calculated_field_depends_on_parameter` edge type (kept distinct from `calculated_field_depends_on_field`).
- `{% condition %}` / `{% endcondition %}` liquid filter support.
- MCP parameter path changes beyond what is needed for the graph fix.
- Any LLM-path changes.
