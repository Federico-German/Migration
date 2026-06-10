## Why

When a Tableau datasource joins multiple physical tables (e.g., Opportunities + Account + User), v2 flattens all columns into a single LookML view. This was the #1 critical issue identified in v1's analysis. The Salesforce fixture has 7 joined tables and 336 columns — all dumped into one view. Correct LookML output requires one view per physical table with proper `sql_on` join clauses in the explore. Without this, every multi-table workbook produces an unusable flat model.

## What Changes

- Extract join metadata (`<relation type='join'>`) and column-to-table ownership (`<cols>` map, `metadata-records` parent) from Tableau XML during inventory extraction
- Add join and column-ownership data to `DatasourceInventory` and `NormalizedDatasource` models
- Split multi-table datasources into separate `NormalizedDatasource` objects at normalization time, one per physical table, with fields assigned to their owning table
- Transform Tableau `[Table].[Field]` ON clauses into LookML `${view.field}` syntax
- Emit deterministic `RelationshipSchema` entries for parsed joins in the baseline, so the LLM enrichment phase receives pre-split views rather than a flat datasource
- Update the LookML renderer and writer to emit multiple views per datasource and wire join blocks in the explore/model file
- Unqualified columns and cross-table calculated fields fall back to the primary table (join-tree root) with a warning

## Non-goals

- LLM-inferred relationship discovery (already exists, unchanged)
- Cardinality inference beyond the static join-type mapping (left → many_to_one, etc.)
- Rewriting cross-table calculated field formulas to use `${view.field}` references (flagged for human review instead)
- Custom SQL datasource splitting (separate improvement 3.2)

## Capabilities

### New Capabilities
- `join-extraction`: Extract join tree structure, column-to-table ownership maps, and ON clauses from Tableau XML datasource elements
- `multi-table-splitting`: Split a joined datasource into per-table normalized datasources with correct field ownership, and produce deterministic join relationships

### Modified Capabilities
- `table-metadata-extraction`: Currently only extracts the first `<relation type='table'>`. Must handle `<relation type='join'>` trees containing multiple tables, and extract the `<cols>` map for column ownership.
- `semantic-model`: `NormalizedDatasource` gains optional join/ownership metadata. Normalization emits multiple datasources from a single joined Tableau datasource.
- `deterministic-baseline`: When a datasource has been pre-split by join structure, the baseline operates per-view naturally. Relationships from parsed joins are included in the `EnrichedSemanticModel`.
- `lookml-generation`: The model file and explore definitions must include `join:` blocks with `relationship:` and `sql_on:` derived from parsed joins, not just one explore per view.

## Impact

- **Models**: `DatasourceInventory` (new fields: joins, cols_map), `NormalizedDatasource` (new field: source_table)
- **Extraction**: `inventory/extractor.py` — new `_extract_joins()`, `_extract_cols_map()` functions
- **Normalization**: `semantic/normalize.py` — new `_split_by_joins()` logic in `_normalize_datasources()`
- **Baseline**: `agent/baseline.py` — `build_deterministic_baseline()` emits join-derived relationships
- **Renderer**: `lookml/renderer.py` — per-table `sql_table_name`
- **Writer**: `lookml/writer.py` — explore join blocks
- **Phases**: `agent/phases.py` — `render_model_content()` already supports relationships, but needs to be wired to parsed joins
- **Test fixtures**: `salesforce_open_pipeline.twbx` is the primary multi-join fixture (7 tables, 24 join relations)
