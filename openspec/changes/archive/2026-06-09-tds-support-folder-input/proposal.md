## Why

Tableau Data Source (`.tds`/`.tdsx`) files are standalone data source definitions — the semantic layer separated from any workbook. They contain connection info, field aliases, calculated fields, custom groupings, sets, default formatting, field visibility, hierarchies, data type overrides, and default aggregations. When a workbook references a published data source, its embedded `<datasource>` stub is often thin — just a connection reference and a few aliases. The real semantic richness lives in the TDS.

The current pipeline only accepts `.twb`/`.twbx` files, which means it misses field definitions, calculated fields, and hierarchies that exist only in TDS files. For a complete semantic layer migration, both files are needed.

## What Changes

- **Folder-based input**: Instead of a single file path, the system accepts a folder containing Tableau files. It discovers `.twb`/`.twbx` and `.tds`/`.tdsx` files by extension. Warnings (not errors) are emitted when either file type is missing, so the pipeline degrades gracefully to workbook-only or datasource-only mode.
- **TDS loading**: New `load_datasource()` function in `ingestion/loader.py` that handles `.tds` (plain XML) and `.tdsx` (zip containing `.tds`), mirroring the existing `load_workbook()` pattern.
- **TDS extraction**: New `extract_datasource_file()` in `inventory/extractor.py` that wraps the existing `_extract_datasources()` logic to handle a `<datasource>` root element (instead of iterating `<datasources>` children inside a workbook).
- **Caption-based merge**: New `inventory/merge.py` module with `merge_tds_into_workbook()`. Matches TDS datasources to workbook datasource stubs by caption. On match, the TDS datasource replaces the thin workbook stub while preserving worksheet/dashboard usage context from the workbook.
- **`NormalizedSemanticLayer`**: Renames `NormalizedWorkbook` to `NormalizedSemanticLayer` with a `source_type` field (`"workbook"`, `"datasource"`, `"combined"`). Worksheets and dashboards become truly optional (empty for TDS-only input). All downstream consumers updated.

## Non-goals

- Multiple workbooks in one folder (first `.twb`/`.twbx` wins for POC).
- Multiple TDS files (first `.tds`/`.tdsx` wins for POC).
- Merge strategies other than caption matching (name, connection fingerprint, etc.).
- TDS-only mode producing worksheets or dashboards (no usage context without a workbook).
- Handling `.tds` files published on Tableau Server via REST API (offline files only).
- UI changes — the folder input is backend/CLI only for now.

## Capabilities

### New Capabilities

- `tds-ingestion`: Loading and parsing `.tds`/`.tdsx` files into `TableauDocument` and extracting `DatasourceInventory` from a standalone datasource root element.
- `folder-discovery`: Scanning an input folder for Tableau files by extension, with warnings for missing file types.
- `tds-workbook-merge`: Caption-based merging of TDS datasource definitions into workbook inventory, enriching thin stubs with full field definitions.

### Modified Capabilities

- `tableau-ingestion`: Supported extensions expand from `{.twb, .twbx}` to `{.twb, .twbx, .tds, .tdsx}`. Error messages and types updated accordingly.
- `workbook-inventory`: `extract_inventory()` still works for workbooks; new `extract_datasource_file()` handles TDS. The existing `_extract_datasources()` internal function is reused.
- `semantic-model`: `NormalizedWorkbook` renamed to `NormalizedSemanticLayer` with `source_type` discriminator. Worksheets/dashboards optional. All downstream type references updated.

## Impact

- **Code**: `ingestion/loader.py`, `ingestion/errors.py`, `inventory/extractor.py`, `inventory/merge.py` (new), `semantic/models.py`, `semantic/normalize.py`, `semantic/graph.py`, `lookml/writer.py`, `agent/tools.py`, `agent/phases.py`
- **Schema**: `NormalizedWorkbook → NormalizedSemanticLayer` — **BREAKING** for any code deserializing `NormalizedWorkbook` by class name (agent phases, LookML writer, graph builder, tests)
- **Tests**: New unit tests for TDS loading, extraction, folder discovery, and merge. Existing tests updated for the `NormalizedSemanticLayer` rename.
- **Dependencies**: None (pure Python, no new packages)
