## 1. Inventory Layer — Model + Extraction

- [x] 1.1 RED: Add test for `DatasourceInventory.custom_sql` field (`tests/unit/test_sql_table_name_extraction.py`) — construct a `DatasourceInventory` with `custom_sql="SELECT 1"` and assert the field is stored; construct without it and assert `None`.
- [x] 1.2 GREEN: Add `custom_sql: Optional[str] = None` to `DatasourceInventory` in `src/tableau_migrate/inventory/models.py`.
- [x] 1.3 RED: Add test that custom SQL text is extracted from `<relation type="text">` (`tests/unit/test_sql_table_name_extraction.py`) — load `workbook_with_relation.twb`, find the `custom_sql_ds` datasource, assert `custom_sql == "SELECT * FROM orders WHERE active = 1"`.
- [x] 1.4 RED: Add test that table-based datasource has `custom_sql=None` — load same fixture, find `orders_db`, assert `custom_sql is None`.
- [x] 1.5 GREEN: Update `_extract_datasources()` in `src/tableau_migrate/inventory/extractor.py` — after calling `_extract_relation_metadata()`, extract SQL text from `<relation type="text">` children of `conn_el` when `table_name` is `None`. Pass to `DatasourceInventory(custom_sql=...)`.

## 2. Semantic Model Layer — NormalizedDatasource

- [x] 2.1 RED: Add test for `NormalizedDatasource.custom_sql` field (`tests/unit/test_normalization.py`) — construct with `custom_sql="SELECT 1"` and assert stored; construct without and assert `None`.
- [x] 2.2 GREEN: Add `custom_sql: Optional[str] = None` to `NormalizedDatasource` in `src/tableau_migrate/semantic/models.py`.
- [x] 2.3 RED: Add test that normalization passes `custom_sql` through (`tests/unit/test_normalization.py`) — build a `DatasourceInventory` with `custom_sql` set, normalize, assert `NormalizedDatasource.custom_sql` matches.
- [x] 2.4 GREEN: Update `_normalize_datasources()` in `src/tableau_migrate/semantic/normalize.py` — pass `custom_sql=ds.custom_sql` when constructing `NormalizedDatasource` (line ~491).

## 3. Renderer Layer — derived_table Emission

- [x] 3.1 RED: Add test that custom SQL datasource renders `derived_table` block (`tests/unit/test_lookml_renderer.py`) — build `NormalizedDatasource` with `custom_sql="SELECT * FROM orders WHERE active = 1"`, call `render_view()`, assert output contains `derived_table: {` and `sql: SELECT * FROM orders WHERE active = 1 ;;`, and does NOT contain `sql_table_name:`.
- [x] 3.2 RED: Add test that regular datasource still renders `sql_table_name` — build `NormalizedDatasource` with `custom_sql=None`, call `render_view()`, assert output contains `sql_table_name:` and does NOT contain `derived_table:`.
- [x] 3.3 RED: Add test that fields in custom SQL view use `${TABLE}` refs — build a custom SQL datasource with a dimension, assert rendered output contains `${TABLE}.field_name`.
- [x] 3.4 GREEN: Update `render_view()` in `src/tableau_migrate/lookml/renderer.py` — before emitting `sql_table_name:`, check `ds.custom_sql`. If set, emit `derived_table: { sql: <custom_sql> ;; }` instead.

## 4. Verification

- [x] 4.1 Run full unit test suite to confirm no regressions: `make test` or `pytest tests/unit/ -x`.
- [x] 4.2 Verify existing `test_custom_sql_relation_yields_none_and_warning` still passes (backward compat for schema/table_name being None).
