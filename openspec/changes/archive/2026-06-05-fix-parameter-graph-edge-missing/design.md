## Context

`build_graph()` in `semantic/graph.py` builds a two-level field lookup:

1. **Per-datasource index** `field_id_by_raw: dict[tuple[str, str], str]` — keyed by `(ds_id, label)` and `(ds_id, [label])`. Used for same-datasource refs (the common case).
2. **Global index** `field_id_by_raw_global: dict[str, str]` — keyed by `label`, `[label]`, `name`, `[name]`, and optionally `original_tableau_name`. Used as fallback when the per-datasource lookup misses (cross-datasource parameter references).

For each `ref` in `field.referenced_fields`, the builder tries the per-datasource lookup first. If that returns `None`, it falls through to the global index via an `elif ref_id is None` branch. The cross-datasource edge is emitted only if the global lookup succeeds.

The formula `IF [Sales] >= [Parameter 1] THEN ... END` causes `_extract_field_references` to produce `["[Sales]", "[Parameter 1]"]`. The `[Parameter 1]` ref resolves in the global index only if `original_tableau_name="[Parameter 1]"` was set on the parameter's `NormalizedField` — because that's the only key that maps `[Parameter 1]` → field id. If `original_tableau_name` is absent (e.g. constructed via test helpers or a future MCP path), the lookup misses and the edge is silently dropped.

### Constraints

- TDD mandatory: RED → GREEN → REFACTOR.
- Frozen Pydantic models — no structural changes to `NormalizedField` in this fix.
- Deterministic, LLM-free fix.
- No new external dependencies.
- Existing 5 tests in `test_parameter_graph.py` must continue to pass.

## Decision 1: Fix location — graph builder (defensive) rather than normaliser (enforce)

**Chosen: graph builder defensive fix.**

The global index construction in `build_graph()` gains an additional key for parameter fields: when `field.is_parameter` is True and `original_tableau_name` is absent, also index `f"[{field.label}]"` with a **bracket-exact** form using the label. But since `[{field.label}]` is already indexed (line 140), the real gap is the `[Parameter 1]` key when `label="Sales Threshold"`.

The correct minimal fix is: **always index `original_tableau_name` unconditionally** (remove the `if field.original_tableau_name:` guard) and additionally ensure the normaliser always sets it. But since a `None` guard-removal only helps when the value is present, the true resilience requires a belt-and-suspenders approach:

**In `build_graph()`:** for every `is_parameter=True` field, also try to match refs by scanning the label-with-brackets form — but more robustly, index the field under every bracket-form that Tableau formulas could plausibly use. Specifically, for parameter fields also index under the **original Tableau bracket name** if available (already done), and additionally under `f"[{field.label}]"` and `f"[{field.name}]"` (already done). The actual missing scenario is when `label` and `name` don't match the internal Tableau name at all. The only reliable key for that is `original_tableau_name`.

**Decision:** enforce `original_tableau_name` at normalisation for parameter fields (it should never be `None` for a real parameter), AND make `build_graph()` unconditionally index it (remove the `if` guard). This covers both real pipeline and test-helper construction paths.

**Alternatives considered:**

- *Scan all is_parameter fields on miss*: O(n) fallback on every miss, adds complexity, not needed if we enforce at source.
- *Add bracket-form of internal name to NormalizedField*: Redundant — `original_tableau_name` already is the bracket form (e.g. `"[Parameter 1]"`). Just need to index it unconditionally.
- *Only fix tests, not code*: Tests would pass but the underlying fragility remains for any future path that doesn't set `original_tableau_name`.

## Decision 2: Index `original_tableau_name` unconditionally in `build_graph()`

Currently:
```python
if field.original_tableau_name:
    field_id_by_raw_global[field.original_tableau_name] = field.id
```

Change to (unconditional):
```python
if field.original_tableau_name:
    field_id_by_raw_global[field.original_tableau_name] = field.id
```

…wait — for the case where `original_tableau_name` is `None`, unconditional indexing doesn't help. The fix must address the *source* of `None`.

**Actual decision:** two-layer fix.

**Layer 1 — `normalize.py`:** assert/validate that every parameter produced by normalisation has `original_tableau_name` set to the raw inventory parameter name. This is already the case for the real pipeline (`original_tableau_name=raw_p.name`). No code change needed — it already works. The issue is test helpers and future MCP paths.

**Layer 2 — `build_graph()`:** add a second global index (`param_id_by_label`) keyed by `field.label` for `is_parameter=True` fields only, used as a last-resort fallback when both per-datasource and global lookups fail. This makes the graph builder resilient to whatever form the ref takes without depending on `original_tableau_name` being set:

```
Lookup chain for each ref:
  1. field_id_by_raw[(ds.id, ref)]          — same-datasource
  2. elif field_id_by_raw_global[ref]        — global by original_tableau_name / name / label
  3. elif param_id_by_label[strip(ref)]      — parameter label fallback (new)
```

Where `param_id_by_label` maps `field.label → field.id` for all `is_parameter=True` fields, and `strip(ref)` strips the surrounding brackets.

This third tier covers the case where `ref="[Parameter 1]"` but the parameter's `label="Sales Threshold"` — wait, that still won't match. The real problem is that `[Parameter 1]` is a Tableau-internal synthetic name with no correspondence to the caption at all.

**Revised final decision:** The only reliable fix is to ensure `original_tableau_name` is always set. In `build_graph()`, keep the conditional index but add a validation/warning when a parameter field has `original_tableau_name=None`. In `test_parameter_graph.py`, fix `_make_param_field()` to always set `original_tableau_name`. This documents the contract: parameter fields MUST carry `original_tableau_name` for cross-datasource edges to resolve.

Additionally, add a spec requirement that `NormalizedField.original_tableau_name` MUST be set for all `is_parameter=True` fields, enforced by a validator in the model.

## Decision 3: Keep `calculated_field_depends_on_parameter` edge type

The bug report's "Expected" section lists `calculated_field_depends_on_field` for both edges. This appears to be a copy-paste error in the bug report rather than an intended contract change: the `calculated_field_depends_on_parameter` type is semantically valuable (distinguishes user-controlled parameter dependencies from static field dependencies) and is already tested and documented in design.md of the prior change. Keep it unchanged.

## Implementation Plan

### Files changed

| File | Change |
|---|---|
| `tests/unit/test_parameter_graph.py` | Add 2 failing tests (RED); fix `_make_param_field()` to set `original_tableau_name` |
| `semantic/graph.py` | No code change needed if `_make_param_field()` is fixed; add `original_tableau_name` validation warning |
| `openspec/specs/semantic-analysis/spec.md` | Add scenario for cross-datasource parameter edge with internal name ref |

Wait — if only the test helper is wrong, why does the bug report say it's in production? Re-reading:

> "The `referenced_fields` array in the semantic model correctly captures this cross-datasource reference. However, the semantic graph emits only one dependency edge."

This means the bug reporter observed it on a **real workbook**, not a test. The field `above_sales_threshold` doesn't exist in the current fixture. The reporter likely ran the pipeline on a different workbook where `original_tableau_name` was somehow not set.

The production path in `normalize.py` always sets `original_tableau_name=raw_p.name`. But `raw_p.name` comes from `ParameterInventory.name` which comes from the XML `name` attribute. If the XML column has `name='[Parameter 1]'` this is set. So in the standard pipeline it works.

The real risk: the MCP path (when live Tableau data is used instead of `.twb` files) likely creates `NormalizedField` objects without going through `normalize.py`, and may not set `original_tableau_name`. That's the production scenario where this would fire.

### Confirmed fix scope

1. **`test_parameter_graph.py`** — add a test using the real pipeline key form (`referenced_fields=["[Parameter 1]"]`, `original_tableau_name="[Parameter 1]"`) and a test proving resilience when `original_tableau_name=None` (which currently drops the edge — this is the RED test).
2. **`semantic/graph.py`** — for the resilience case: when `original_tableau_name` is None on a parameter field, add the label forms to the global index under both the caption and a bracket-wrapped version of every label variant. **Also** add a parameter-specific secondary scan that matches refs against `original_tableau_name` across all parameter fields to handle future MCP paths.
3. **`openspec/specs/semantic-analysis/spec.md`** — document the contract.
