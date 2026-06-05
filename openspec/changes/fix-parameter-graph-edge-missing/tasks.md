## 1. RED — Failing tests that expose the bug

- [ ] 1.1 **Test: real pipeline path covered** — add `test_internal_name_ref_with_original_tableau_name` to `tests/unit/test_parameter_graph.py`. Construct a parameter `NormalizedField` with `original_tableau_name="[Parameter 1]"`, label `"Sales Threshold"`, and a calc field with `referenced_fields=["[Sales]", "[Parameter 1]"]`. Assert both `(calc_id, sales_id)` and `(calc_id, param_id)` edges are present in the graph. Must **PASS** (validates current production path works).

- [ ] 1.2 **Test: resilience when `original_tableau_name=None`** — add `test_internal_name_ref_without_original_tableau_name` to `tests/unit/test_parameter_graph.py`. Construct the same scenario but with `original_tableau_name=None` on the parameter field and `referenced_fields=["[Sales]", "[Parameter 1]"]`. Assert the `(calc_id, param_id)` edge is still produced. Must **FAIL** before the fix (RED).

- [ ] 1.3 **Test: `_make_param_field()` helper documents the contract** — update `_make_param_field()` in `test_parameter_graph.py` to accept an optional `original_tableau_name` argument (default `None`). Existing tests remain unchanged. New tests in 1.1 and 1.2 pass `original_tableau_name` explicitly so intent is clear.

## 2. GREEN — Fix `build_graph()` to be resilient

- [ ] 2.1 **Implement resilience fallback in `semantic/graph.py`** — after building `field_id_by_raw_global`, build a secondary index `param_field_by_bracket_label: dict[str, str]` mapping `f"[{field.label}]"` → `field.id` for all `is_parameter=True` fields. In the dependency edge loop, add a third lookup tier: if both `field_id_by_raw.get((ds.id, ref))` and `field_id_by_raw_global.get(ref)` return `None`, try `param_field_by_bracket_label.get(ref)` — but this still won't help for `[Parameter 1]` when `label="Sales Threshold"`.

  **Correct implementation:** extend the global index to also index each parameter field under its `original_tableau_name` unconditionally when present (already done), AND add a scan-on-miss: when the global lookup returns `None` for a ref that looks like a Tableau parameter name pattern (`[Parameter \d+]` or similar), iterate all `is_parameter=True` fields across all datasources and return the one whose `original_tableau_name` matches. This scan is O(params) and only triggers on cache miss.

  Simpler alternative that covers the same ground: build `param_id_by_original_name` as an explicit dict from `original_tableau_name → field.id` for all parameter fields, used as a final fallback. This is clean, O(1) lookup, and doesn't require label matching.

  **Final implementation:** add `param_id_by_original_name` dict built before the dependency edge loop. In the `elif ref_id is None` branch, after the global lookup fails, try `param_id_by_original_name.get(ref)` as a third fallback tier. Emit `calculated_field_depends_on_parameter` edge if found.

  Wait — `param_id_by_original_name` is already a subset of `field_id_by_raw_global` (which indexes `original_tableau_name`). The actual gap is only when `original_tableau_name=None`. So the third tier needs to match refs against parameter fields by some other key. The only remaining key that could match `[Parameter 1]` when `original_tableau_name=None` is if `label` or `name` happens to equal `Parameter 1` or `parameter_1`. There is no deterministic way to match `[Parameter 1]` → `label=Sales Threshold` without `original_tableau_name`.

  **True minimal fix:** in `build_graph()`, when `field.is_parameter` and `field.original_tableau_name` is `None`, emit a warning log. The graph cannot resolve the edge without the original name. The actual production fix is in `normalize.py` and any future MCP path: always set `original_tableau_name` on parameter fields.

- [ ] 2.2 **Enforce `original_tableau_name` in `normalize.py`** — add an assertion after constructing each parameter `NormalizedField`: `assert raw_p.name, "Parameter must have a name (original Tableau bracket name)"`. This is already true for all `.twb` inputs but makes the contract explicit.

- [ ] 2.3 **Fix `_make_param_field()` test helper** — update `_make_param_field()` in `test_parameter_graph.py` to require `original_tableau_name` parameter (no default). Update the two existing calls in the test class to pass an appropriate value (e.g. `"[Parameter 1]"` or `"[Param]"`). This ensures all future tests constructed via the helper have the correct shape.

- [ ] 2.4 **Run tests** — all 5 original tests plus the new 1.1 test pass; test 1.2 now passes (GREEN).

## 3. REFACTOR — Spec and documentation

- [ ] 3.1 **Update `openspec/specs/semantic-analysis/spec.md`** — add a scenario under the graph-building requirement: "When a calculated field references a Tableau parameter by its internal bracket name (e.g. `[Parameter 1]`), the graph SHALL emit a `calculated_field_depends_on_parameter` edge to the parameter node. This requires `NormalizedField.original_tableau_name` to be set on the parameter field."

- [ ] 3.2 **Verify full unit suite** — run `pytest tests/unit/ -m unit` (or without `-m` flag). All tests pass with no regressions.
