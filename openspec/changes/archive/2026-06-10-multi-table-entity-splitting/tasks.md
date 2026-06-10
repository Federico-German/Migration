## 1. Models — JoinInventory and NormalizedJoinRelationship

- [x] 1.1 RED: Write tests for `JoinInventory` model (frozen, required fields, round-trip via model_dump/model_validate) — `tests/unit/test_join_models.py`
- [x] 1.2 GREEN: Add `JoinInventory` Pydantic model to `src/tableau_migrate/inventory/models.py` (fields: `left_table`, `right_table`, `join_type`, `on_clause`)
- [x] 1.3 RED: Write tests for `DatasourceInventory` with new `joins: List[JoinInventory]` and `cols_map: Dict[str, str]` fields (default empty, backward-compatible round-trip)
- [x] 1.4 GREEN: Add `joins` and `cols_map` fields to `DatasourceInventory` in `src/tableau_migrate/inventory/models.py`
- [x] 1.5 RED: Write tests for `NormalizedJoinRelationship` model and `NormalizedDatasource.source_table` field — `tests/unit/test_join_models.py`
- [x] 1.6 GREEN: Add `NormalizedJoinRelationship` to `src/tableau_migrate/semantic/models.py`, add `source_table: Optional[str]` to `NormalizedDatasource`, add `join_relationships: List[NormalizedJoinRelationship]` to `NormalizedSemanticLayer`

## 2. Extraction — Join tree parsing and cols map

- [x] 2.1 RED: Write tests for `_extract_joins()` — flat join (2 table children), nested join tree, missing joins, join type default, ON clause from expression ops — `tests/unit/test_join_extraction.py`
- [x] 2.2 GREEN: Implement `_extract_joins()` in `src/tableau_migrate/inventory/extractor.py` — recursive tree flattening, deepest-left-most table name extraction
- [x] 2.3 RED: Write tests for `_extract_cols_map()` — cols element present, absent, bracket stripping — `tests/unit/test_join_extraction.py`
- [x] 2.4 GREEN: Implement `_extract_cols_map()` in `src/tableau_migrate/inventory/extractor.py`
- [x] 2.5 RED: Write test that `_extract_datasources()` populates `joins` and `cols_map` on the returned `DatasourceInventory`
- [x] 2.6 GREEN: Wire `_extract_joins()` and `_extract_cols_map()` into `_extract_datasources()` in `src/tableau_migrate/inventory/extractor.py`
- [x] 2.7 RED: Write fixture-based test — `salesforce_open_pipeline.twbx` produces ≥7 JoinInventory entries and non-empty cols_map on the primary datasource
- [x] 2.8 GREEN: Verify fixture test passes (should pass if 2.6 is correct)

## 3. Normalization — Multi-table splitting

- [x] 3.1 RED: Write tests for `_resolve_field_owner()` — cols_map tier, bracket-qualified tier, fallback to primary, warning on fallback — `tests/unit/test_multi_table_split.py`
- [x] 3.2 GREEN: Implement `_resolve_field_owner()` in `src/tableau_migrate/semantic/normalize.py`
- [x] 3.3 RED: Write tests for `_collect_table_names()` — extracts unique table names from joins, primary first — `tests/unit/test_multi_table_split.py`
- [x] 3.4 GREEN: Implement `_collect_table_names()` in `src/tableau_migrate/semantic/normalize.py`
- [x] 3.5 RED: Write tests for `_transform_on_clause()` — `[Table].[Field]` → `${view.field}`, no-op on non-Tableau clauses — `tests/unit/test_multi_table_split.py`
- [x] 3.6 GREEN: Implement `_transform_on_clause()` in `src/tableau_migrate/semantic/normalize.py`
- [x] 3.7 RED: Write tests for `_split_by_joins()` — two-table split (field assignment, table prefix stripping, IDs, names), single-table no-op, unresolvable field warning, join_relationships output — `tests/unit/test_multi_table_split.py`
- [x] 3.8 GREEN: Implement `_split_by_joins()` in `src/tableau_migrate/semantic/normalize.py`
- [x] 3.9 RED: Write test that `_normalize_datasources()` calls `_split_by_joins()` when `joins` is non-empty and returns multiple NormalizedDatasource objects
- [x] 3.10 GREEN: Wire `_split_by_joins()` into `_normalize_datasources()` in `src/tableau_migrate/semantic/normalize.py`
- [x] 3.11 RED: Write fixture-based test — `salesforce_open_pipeline.twbx` normalization produces 7+ NormalizedDatasource objects from the primary datasource, with non-empty join_relationships
- [x] 3.12 GREEN: Verify fixture test passes

## 4. Baseline — Join-derived relationships

- [x] 4.1 RED: Write test that `build_deterministic_baseline()` for a split datasource produces a single-view baseline (field assignment already handled upstream) — `tests/unit/test_baseline_joins.py`
- [x] 4.2 GREEN: Verify existing `build_deterministic_baseline()` works unchanged for split datasources (should pass — each split DS is a normal DS)
- [x] 4.3 RED: Write test that the analyze phase wiring includes `join_relationships` from `NormalizedSemanticLayer` in the `EnrichedSemanticModel` relationships list — `tests/unit/test_baseline_joins.py`
- [x] 4.4 GREEN: Update the analyze phase in `src/tableau_migrate/agent/phases.py` to merge `join_relationships` into the baseline `EnrichedSemanticModel`

## 5. LookML Generation — Join blocks in model file

- [x] 5.1 RED: Write tests for `_render_model()` / `render_model_content()` with join_relationships — produces `join:` blocks with `relationship:` and `sql_on:` inside the correct explore — `tests/unit/test_lookml_joins.py`
- [x] 5.2 GREEN: Update `_render_model()` in `src/tableau_migrate/lookml/writer.py` to accept and render join relationships
- [x] 5.3 RED: Write test that `write_lookml_project()` produces multiple `.view.lkml` files for a multi-table NormalizedSemanticLayer — `tests/unit/test_lookml_joins.py`
- [x] 5.4 GREEN: Update `write_lookml_project()` in `src/tableau_migrate/lookml/writer.py` to pass join_relationships to `_render_model()`
- [x] 5.5 RED: Write test that split datasource views use their own `sql_table_name` (from `source_table` or `table_name`) — `tests/unit/test_lookml_joins.py`
- [x] 5.6 GREEN: Verify renderer uses per-datasource `table_name` (should work — `render_view()` already reads `ds.table_name`)

## 6. Integration — End-to-end verification

- [x] 6.1 RED: Write end-to-end test — `salesforce_open_pipeline.twbx` produces multiple `.view.lkml` files and a model file with `join:` blocks — `tests/unit/test_multi_table_e2e.py`
- [x] 6.2 GREEN: Verify all integration points work together
- [x] 6.3 RED: Write regression test — single-table fixtures (`simple_workbook.twb`, `edge_case_superstore.twbx`) produce identical output before and after the change — `tests/unit/test_multi_table_e2e.py`
- [x] 6.4 GREEN: Verify no regressions on single-table fixtures
- [x] 6.5 REFACTOR: Review all new code for consistency with existing patterns, remove any dead code, ensure all warnings are structured
