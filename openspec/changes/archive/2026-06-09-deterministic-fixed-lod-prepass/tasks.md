## 1. LOD Parser Module — Tests

- [x] 1.1 Write failing tests for `parse_simple_fixed_lod()` in `tests/unit/test_lod_translator.py`: single-dimension, multi-dimension, all aggregate functions (SUM/AVG/MIN/MAX/COUNT/COUNTD), whitespace variations, returns None for INCLUDE/EXCLUDE/nested/embedded LODs
- [x] 1.2 Write failing tests for `generate_lod_sql()` in `tests/unit/test_lod_translator.py`: single-dim SQL, multi-dim SQL, COUNTD→COUNT(DISTINCT), aggregate alias naming (total/avg/min/max/count/unique)
- [x] 1.3 Write failing tests for view name generation in `tests/unit/test_lod_translator.py`: single-dim naming, multi-dim naming, parent view prefix

## 2. LOD Parser Module — Implementation

- [x] 2.1 Create `src/tableau_migrate/calculations/lod_translator.py` with `_SIMPLE_FIXED_LOD_RE` regex, `LodParseResult` dataclass, and `parse_simple_fixed_lod(formula) → LodParseResult | None`
- [x] 2.2 Implement `generate_lod_sql(parse_result, parent_view) → str` in `lod_translator.py`
- [x] 2.3 Implement `generate_lod_view_name(parent_view, parse_result) → str` in `lod_translator.py`
- [x] 2.4 Verify all tests from 1.1–1.3 pass (GREEN)

## 3. Translator Update — Tests

- [x] 3.1 Update existing test `test_lod_expressions_are_high_risk` in `tests/unit/test_calculation_translation.py` — split into: simple FIXED → `status="supported"` with SQL; INCLUDE/EXCLUDE/embedded → `needs_human_review` (unchanged)
- [x] 3.2 Add test: `translate_formula("{FIXED [Customer ID] : SUM([Sales])}")` returns `status="supported"` with non-None `sql_candidate` containing `SELECT` and `GROUP BY`

## 4. Translator Update — Implementation

- [x] 4.1 Modify `translate_formula()` in `src/tableau_migrate/calculations/translator.py`: replace the blanket `_LOD_RE` hard-reject with conditional logic — try `parse_simple_fixed_lod()` first, return supported if match, else fall through to existing `needs_human_review`
- [x] 4.2 Verify tests from 3.1–3.2 pass (GREEN)

## 5. Baseline Builder — Tests

- [x] 5.1 Write failing test in `tests/unit/test_baseline_lod_prepass.py`: datasource with `{FIXED [Customer ID] : SUM([Sales])}` → baseline output has 2 views (parent + derived), 1 relationship, original field reclassified as dimension
- [x] 5.2 Write failing test: non-matching LOD (`SUM([Sales]) / {FIXED [Region] : SUM([Sales])}`) → field retains `lookml_type="derived_table"`, `needs_human_review=True`
- [x] 5.3 Write failing test: multi-dimension FIXED → `join_field="region, category"` in relationship
- [x] 5.4 Write failing test: derived-table view has dimension fields with correct names and `primary_key=True` on join dimension
- [x] 5.5 Write failing test: baseline output with FIXED LOD validates as `EnrichedSemanticModel(**result)`
- [x] 5.6 Write failing test: multiple FIXED LODs in one datasource → multiple derived views and relationships

## 6. Baseline Builder — Implementation

- [x] 6.1 Import `parse_simple_fixed_lod`, `generate_lod_sql`, `generate_lod_view_name` in `src/tableau_migrate/agent/baseline.py`
- [x] 6.2 Add LOD pre-pass logic inside `build_deterministic_baseline()`: after `classify_field()` returns `lod_expression`, call parser; on match, build derived-table view dict, relationship dict, and reclassify field
- [x] 6.3 Update return value to include `derived_views` in the `views` list and populate `relationships`
- [x] 6.4 Verify all tests from 5.1–5.6 pass (GREEN)

## 7. Existing Test Fixes

- [x] 7.1 Update `tests/unit/test_field_classification.py` if any assertions about LOD confidence/status change
- [x] 7.2 Update `tests/unit/test_baseline.py` existing LOD scenarios to expect new multi-view behavior for simple FIXED (or verify they test complex LODs and remain unchanged)
- [x] 7.3 Run full unit test suite (`pytest tests/unit/ -x`) — fix any breakage from the new behavior

## 8. Integration Verification

- [x] 8.1 Run `pytest tests/unit/ -x --tb=short` — all pass (1055 passed)
- [x] 8.2 Run `pytest tests/integration/ -x --tb=short -k "not llm"` — 30 passed (1 pre-existing failure unrelated)
- [x] 8.3 Run smoke test with a fixture containing FIXED LODs (e.g., `edge_case_superstore.twbx`) and verify derived-table views appear in the baseline output
