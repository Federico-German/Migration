## Why

Tableau datasources backed by custom SQL (`<relation type="text">`) are common in enterprise workbooks. The extractor already detects these relations and emits a warning, but discards the actual SQL text — producing a view with a bogus `sql_table_name` instead of a correct `derived_table` block. This means any workbook with custom SQL datasources generates invalid LookML that requires manual correction.

## What Changes

- Extract the SQL text from `<relation type="text">` elements and store it on `DatasourceInventory.custom_sql`.
- Carry the custom SQL through `NormalizedDatasource.custom_sql` during normalization.
- In the renderer, emit a `derived_table: { sql: ... ;; }` block instead of `sql_table_name:` when `custom_sql` is present.
- Retain the existing warning for human review (custom SQL often needs dialect-specific adjustments).

## Non-goals

- **SQL dialect translation**: The custom SQL is emitted as-is. Dialect-specific adjustments (Snowflake → BigQuery, etc.) are left to the LLM agent or human review.
- **Custom SQL parsing/analysis**: No attempt to parse the SQL to extract tables, columns, or joins within the custom SQL query.
- **Custom SQL for joined datasources**: If a datasource has both custom SQL and joins, the custom SQL is stored but join-splitting behavior is unaffected (the SQL lives inside the derived table).

## Capabilities

### New Capabilities
- `custom-sql-extraction`: Extract custom SQL text from `<relation type="text">` elements, carry it through the semantic model, and render it as a LookML `derived_table` block.

### Modified Capabilities
- `table-metadata-extraction`: The "custom SQL relation is skipped" scenario gains a new requirement — the SQL text itself must be extracted (not just detected).
- `semantic-model`: `NormalizedDatasource` gains an optional `custom_sql` field.
- `lookml-generation`: Views backed by custom SQL emit `derived_table: { sql: ... ;; }` instead of `sql_table_name:`.

## Impact

- **Models**: `DatasourceInventory` (`inventory/models.py`) and `NormalizedDatasource` (`semantic/models.py`) gain an `Optional[str]` field.
- **Extractor**: `_extract_relation_metadata` in `inventory/extractor.py` — small change to extract `.text` from `<relation type="text">`.
- **Normalizer**: `normalize.py` — pass-through of the new field.
- **Renderer**: `lookml/renderer.py` — branch in `render_view()` for `derived_table` vs `sql_table_name`.
- **Tests**: New and updated tests in `tests/unit/` for each layer. Existing test fixture (`workbook_with_relation.twb`) already contains a custom SQL datasource.
- **No new dependencies.**
