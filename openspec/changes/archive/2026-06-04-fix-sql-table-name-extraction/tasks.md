## 1. Models — Add schema and table_name fields

- [x] 1.1 Write tests for `DatasourceInventory` with `schema` and `table_name` Optional fields (verify None defaults, verify values round-trip through model_dump/model_validate)
- [x] 1.2 Add `schema: Optional[str] = None` and `table_name: Optional[str] = None` to `DatasourceInventory` in `inventory/models.py`
- [x] 1.3 Write tests for `NormalizedDatasource` with `schema` and `table_name` Optional fields
- [x] 1.4 Add `schema: Optional[str] = None` and `table_name: Optional[str] = None` to `NormalizedDatasource` in `semantic/models.py`

## 2. Extractor — Parse `<relation>` elements

- [x] 2.1 Create test fixture TWB file with `<relation type="table" table="[PUBLIC].[ORDERS]" name="ORDERS" />` inside `<connection>`
- [x] 2.2 Write tests for extraction: schema+table present, table only, no relation, custom SQL relation, multiple relations
- [x] 2.3 Implement `<relation>` parsing in `_extract_datasources` in `inventory/extractor.py`: find first `<relation type="table">`, strip brackets from `table` attr, split on `.` to get schema/table_name
- [x] 2.4 Verify existing tests still pass (backward compat with fixtures lacking `<relation>`)

## 3. Normalizer — Propagate schema and table_name

- [x] 3.1 Write tests that `_normalize_datasources` passes `schema` and `table_name` through to `NormalizedDatasource`
- [x] 3.2 Update `_normalize_datasources` in `semantic/normalize.py` to propagate `schema` and `table_name` from `DatasourceInventory` to `NormalizedDatasource`

## 4. Renderer — Build qualified sql_table_name

- [x] 4.1 Write tests for `render_view` with schema+table (expect `sql_table_name: PUBLIC.ORDERS ;;`), table only, and no table metadata (fallback to ds.name)
- [x] 4.2 Update `render_view` in `lookml/renderer.py` to build `sql_table_name` from `ds.schema` and `ds.table_name`, falling back to `ds.name`
- [x] 4.3 Verify existing renderer tests still pass

## 5. Agent baseline — Include table metadata

- [x] 5.1 Write tests that `build_deterministic_baseline` includes `sql_table_name` (or equivalent metadata) built from schema/table_name in the view dict
- [x] 5.2 Update `build_deterministic_baseline` in `agent/baseline.py` to include `sql_table_name` field in the view dict constructed from datasource schema/table metadata

## 6. Writer — Verify model writer uses correct table names

- [x] 6.1 Write an integration test that `write_lookml_project` produces view files with correct `sql_table_name` for a NormalizedWorkbook with schema/table metadata
- [x] 6.2 Verify the model writer path remains unaffected (it delegates to `render_view`)
