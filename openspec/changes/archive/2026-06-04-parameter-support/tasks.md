## 1. Test Fixture

- [x] 1.1 Create `tests/fixtures/workbook_with_parameters.twb` — Tableau XML with a `Parameters` datasource containing: one integer range parameter (`Sales Threshold`, default 500, range 0–10000), one string list parameter (`Select Region`, default "East", allowed: East/West/South/North), one date range parameter, and one all-domain parameter. Include a data datasource with a calculated field referencing `[Parameter 1]` via `IF [Sales] >= [Parameter 1] THEN "Above Threshold" ELSE "Below Threshold" END`.

## 2. Models — ParameterInventory and NormalizedField Extensions

- [x] 2.1 **Tests** for `ParameterInventory` model: construction, frozen immutability, field access, validation with all domain types (range/list/all)
- [x] 2.2 **Implement** `ParameterInventory` Pydantic model in `inventory/models.py` with fields: `name`, `caption`, `datatype`, `domain_type`, `default_value`, `range_min`, `range_max`, `allowed_values`
- [x] 2.3 **Tests** for `DatasourceInventory.parameters` field: verify it defaults to empty list, accepts `ParameterInventory` items, round-trips through `model_dump`/`model_validate`
- [x] 2.4 **Implement** `parameters: List[ParameterInventory]` on `DatasourceInventory`
- [x] 2.5 **Tests** for `NormalizedField` parameter metadata: `is_parameter=False` by default, parameter fields carry `param_domain_type`, `param_default_value`, `param_allowed_values`, `param_range`
- [x] 2.6 **Implement** optional parameter metadata fields on `NormalizedField` in `semantic/models.py`

## 3. Extractor — Parameter Detection

- [x] 3.1 **Tests** for parameter extraction: range parameter detected from `param-domain-type="range"`, list parameter detected from `param-domain-type="list"`, all-domain parameter detected, regular columns without `param-domain-type` unchanged, parameters excluded from `fields` and `calculated_fields`
- [x] 3.2 **Implement** parameter detection branch in `inventory/extractor.py` `_extract_datasources()` — check `col_el.get("param-domain-type")` before the existing `calc_el` check
- [x] 3.3 **Tests** for no LLM calls during parameter extraction (sentinel check)

## 4. Normalizer — Parameter Propagation

- [x] 4.1 **Tests** for normalizer: parameter columns produce `NormalizedField` with `is_parameter=True` and correct `param_*` metadata; non-parameter fields have `is_parameter=False`; parameter names participate in collision resolution
- [x] 4.2 **Implement** parameter normalization in `semantic/normalize.py` `_normalize_datasources()` — iterate `ds.parameters` alongside fields and calculated fields, set `is_parameter=True` and propagate metadata

## 5. Translator — Liquid Parameter Syntax

- [x] 5.1 **Tests** for `translate_formula()` with `parameters` dict: IF formula with parameter ref emits `{% parameter name %}`, arithmetic with parameter ref emits liquid, CASE/WHEN with parameter ref emits liquid, IIF with parameter ref emits liquid, formula with no parameters unchanged, empty parameters dict is backward compatible
- [x] 5.2 **Implement** `parameters: dict[str, str] = {}` argument on `translate_formula()`; update `_translate_condition()` and `_translate_value()` to check parameter dict before calling `_field_name_to_sql()`

## 6. Renderer — Parameter Blocks and Liquid Protection

- [x] 6.1 **Tests** for `_render_parameter()`: integer range → `type: number` + `default_value`, string list → `type: string` + `allowed_value` blocks, date → `type: date`, parameter blocks appear before dimensions in view output
- [x] 6.2 **Implement** `_render_parameter(field: NormalizedField) -> List[str]` in `lookml/renderer.py`
- [x] 6.3 **Tests** for `_tableau_refs_to_lookml()` liquid protection: `{% parameter x %}` preserved, bare column refs still converted, mixed content handled correctly
- [x] 6.4 **Implement** liquid tag protection in `_tableau_refs_to_lookml()` — protect `{% ... %}` with placeholders before regex, restore after
- [x] 6.5 **Tests** for `render_view()` with parameter fields: parameter blocks rendered, ordering correct, excluded fields list excludes parameters
- [x] 6.6 **Implement** parameter rendering in `render_view()` — iterate fields, render parameters first, then regular fields

## 7. Graph Builder — Cross-Datasource Parameter Edges

- [x] 7.1 **Tests** for graph edges: same-datasource field ref resolves as before, cross-datasource parameter ref resolves via global fallback, edge type is `calculated_field_depends_on_parameter`, missing refs still silently skipped
- [x] 7.2 **Implement** global field lookup fallback in `semantic/graph.py` `build_graph()` — build `field_id_by_raw_global` dict, fall back when same-datasource lookup fails, use distinct edge type for parameter dependencies

## 8. Baseline Builder — Parameter Context

- [x] 8.1 **Tests** for `build_deterministic_baseline()` with parameters: parameter fields in output have `is_parameter=True` + `param_type` + `param_default`; calculated fields referencing parameters have `{% parameter %}` in SQL; output validates against `EnrichedSemanticModel`
- [x] 8.2 **Implement** parameter context collection in `agent/baseline.py` — build parameters dict from sibling datasources, pass to `translate_formula()`
- [x] 8.3 **Tests** for `FieldSchema` parameter extensions: `is_parameter`, `param_type`, `param_default`, `param_allowed_values` fields exist and validate
- [x] 8.4 **Implement** parameter metadata fields on `FieldSchema` in `agent/schemas.py`

## 9. Integration Verification

- [x] 9.1 **Integration test**: Full pipeline on `workbook_with_parameters.twb` — ingest → normalize → graph → baseline → render. Verify: parameter block in LookML output, `{% parameter %}` in calculated field SQL, parameter edge in graph, no hardcoded literal values
- [x] 9.2 Verify all existing tests still pass (no regressions from model changes)
