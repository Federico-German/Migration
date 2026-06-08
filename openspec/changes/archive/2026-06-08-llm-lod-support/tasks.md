## 1. Test Fixture

- [x] 1.1 Create `tests/fixtures/workbook_with_lod.twb` — Tableau XML containing a datasource with: one FIXED LOD field (`{FIXED [Customer ID] : SUM([Sales])}`), one INCLUDE LOD field (`{INCLUDE [Order ID] : SUM([Sales])}`), one EXCLUDE LOD field (`{EXCLUDE [Category] : AVG([Discount])}`), one nested LOD field (`{FIXED [Category] : AVG({FIXED [Product] : SUM([Sales])})}`), and one formula with embedded LOD (`SUM([Sales]) / {FIXED [Region] : SUM([Sales])}`). Include regular fields and calculated fields alongside the LOD fields.

## 2. Classification — LOD Category

- [x] 2.1 **Tests** (`tests/unit/test_field_classification.py`): Simple FIXED LOD → `lod_expression`; INCLUDE LOD → `lod_expression`; EXCLUDE LOD → `lod_expression`; nested LOD → `unsupported` (unchanged); embedded LOD in larger formula → `lod_expression`; non-LOD formulas → unchanged behavior
- [x] 2.2 **Implement** nested LOD detection in `classification/rules.py` — add `_is_nested_lod()` function detecting `{FIXED|INCLUDE|EXCLUDE` appearing twice in a formula
- [x] 2.3 **Implement** `lod_expression` category in `classify_field()` — change `_is_lod()` branch from returning `unsupported` to returning `lod_expression` with `confidence=0.0`, `human_review_recommended=True`; nested LODs still return `unsupported`

## 3. Baseline — LOD Mapping

- [x] 3.1 **Tests** (`tests/unit/test_baseline.py`): Field classified as `lod_expression` → baseline output has `lookml_type="derived_table"`, `needs_human_review=True`; original formula preserved in output
- [x] 3.2 **Implement** new `CATEGORY_TO_LOOKML_MAP` entry in `agent/baseline.py`: `"lod_expression": {"lookml_type": "derived_table", "needs_human_review": True}`

## 4. Renderer — Skip derived_table Fields

- [x] 4.1 **Tests** (`tests/unit/test_renderer.py`): Field with `lookml_type="derived_table"` (detected by formula matching `_LOD_RE`) → excluded from `render_view()` output and added to `excluded_fields`; existing unsupported behavior unchanged
- [x] 4.2 **Verify** renderer already handles this — `_is_unsupported()` in `renderer.py` already checks `_LOD_RE`. If the deterministic renderer path processes `derived_table` fields, it should still skip them. Add tests confirming this; no implementation change expected.

## 5. Analyze Prompt — LOD Instructions

- [x] 5.1 **Tests** (`tests/unit/test_agent_llm.py`): `get_system_prompt("analyze")` contains "LOD" and "derived_table" instructions; prompt mentions creating new views and relationships for LOD fields
- [x] 5.2 **Implement** LOD section in `ANALYZE_SYSTEM_PROMPT` in `agent/prompts.py` — add `## LOD Expression Handling` section with instructions to: parse LOD formula, identify type/dimensions/aggregate/measure, create new ViewSchema for derived table, add RelationshipSchema for join, reclassify original field to dimension with sql referencing new view

## 6. Generate Prompt — Derived Table Instructions

- [x] 6.1 **Tests** (`tests/unit/test_agent_llm.py`): `get_system_prompt("generate")` contains "derived_table" and "derived table" instructions
- [x] 6.2 **Implement** derived table section in `GENERATE_SYSTEM_PROMPT` in `agent/prompts.py` — add `## Derived Table Views` section with instructions to: emit `derived_table: { sql: ... ;; }` for views with null `sql_table_name`, set `primary_key: yes` on join key dimension, use knowledge base LOD patterns as reference

## 7. Documentation Update

- [x] 7.1 **Update** `docs/SUPPORTED_CALCULATIONS.md` — change LOD section from "All LOD variants are unsupported" to: FIXED LOD is LLM-assisted (generates derived table view + explore join), INCLUDE/EXCLUDE are best-effort LLM-assisted with human review recommended, nested LODs remain unsupported

## 8. Integration Verification

- [x] 8.1 **Integration test** (`tests/unit/test_field_classification.py`): End-to-end classification of all LOD types from the fixture — verify FIXED/INCLUDE/EXCLUDE get `lod_expression`, nested gets `unsupported`
- [x] 8.2 **Integration test** (`tests/unit/test_baseline.py`): Full baseline build with LOD fields — verify `derived_table` type, formula preservation, and `needs_human_review` flag
- [x] 8.3 Verify all existing tests still pass (no regressions from classification and baseline changes)
