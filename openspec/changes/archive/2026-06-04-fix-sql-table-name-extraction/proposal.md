## Why

The `sql_table_name` in generated LookML views currently uses `ds.dbname` (the Tableau `<connection dbname="...">` attribute) or falls back to the Tableau internal datasource ID (e.g., `superstore`). Neither value is a valid database table reference. For database-backed datasources, the actual schema and table name live in the `<relation>` element nested inside `<connection>`, which the extractor does not parse. This means every generated LookML view will fail at query time in Looker.

## What Changes

- **Extract `<relation>` element** from Tableau XML `<connection>` nodes to capture `table` (e.g., `[PUBLIC].[ORDERS]`) and `name` attributes.
- **Add `schema` and `table_name` fields** to `DatasourceInventory` and `NormalizedDatasource` models.
- **Propagate schema/table through normalization** so the renderer and agent baseline can build a fully qualified `sql_table_name`.
- **Update the LookML renderer** to emit `sql_table_name: schema.table ;;` (or `database.schema.table`) instead of the datasource ID.
- **Update the agent baseline builder** to include table metadata in the semantic model so the LLM generate phase also has the correct table reference.

## Capabilities

### New Capabilities
- `table-metadata-extraction`: Extracting database schema and table name from Tableau `<connection>/<relation>` XML elements and propagating them through inventory, normalization, and LookML generation.

### Modified Capabilities
- `workbook-inventory`: Data source inventory now includes `schema` and `table_name` fields extracted from `<relation>` elements.
- `lookml-generation`: `sql_table_name` is built from extracted schema/table metadata rather than datasource ID or `dbname`.

## Impact

- **Models**: `DatasourceInventory` (inventory/models.py), `NormalizedDatasource` (semantic/models.py) gain `schema` and `table_name` fields.
- **Extractor**: `inventory/extractor.py` must parse `<relation>` children of `<connection>`.
- **Normalizer**: `semantic/normalize.py` must pass through `schema` and `table_name`.
- **Renderer**: `lookml/renderer.py` `render_view` must build qualified `sql_table_name`.
- **Baseline**: `agent/baseline.py` should include table metadata in the view dict for the LLM generate phase.
- **Tests**: Existing fixtures (`simple_workbook.twb`, `workbook_with_calculations.twb`) lack `<relation>` elements — new fixtures needed.
