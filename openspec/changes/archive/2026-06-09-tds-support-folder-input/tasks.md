## 1. Folder Discovery — Tests

- [x] 1.1 Write failing tests for `scan_input_folder()` in `tests/unit/test_folder_discovery.py`: folder with both TWB+TDS, TWB-only (warns), TDS-only (warns), empty folder raises `NoTableauFilesError`, multiple TWBs (first wins + warning), case-insensitive extension matching
- [x] 1.2 Write failing test for `ScanResult` dataclass: fields populated correctly, `twb_path`/`tds_path` are `Path | None`

## 2. Folder Discovery — Implementation

- [x] 2.1 Create `src/tableau_migrate/ingestion/discovery.py` with `ScanResult` dataclass and `scan_input_folder(path) → ScanResult`
- [x] 2.2 Add `NoTableauFilesError` to `src/tableau_migrate/ingestion/errors.py`
- [x] 2.3 Verify all tests from 1.1–1.2 pass (GREEN)

## 3. TDS Loading — Tests

- [x] 3.1 Write failing tests for `load_datasource()` in `tests/unit/test_tds_loader.py`: parse `.tds` file, extract and parse `.tdsx` file, reject unsupported extension, `.tdsx` with no `.tds` inside raises `MissingDatasourceError`
- [x] 3.2 Write failing test: `load_datasource()` returns `TableauDocument` with `<datasource>` root tag

## 4. TDS Loading — Implementation

- [x] 4.1 Add `MissingDatasourceError` to `src/tableau_migrate/ingestion/errors.py`
- [x] 4.2 Add `load_datasource()` and `_extracted_tds()` to `src/tableau_migrate/ingestion/loader.py`
- [x] 4.3 Verify all tests from 3.1–3.2 pass (GREEN)

## 5. TDS Extraction — Tests

- [x] 5.1 Write failing tests for `extract_datasource_file()` in `tests/unit/test_tds_extractor.py`: fields extracted, calculated fields extracted, parameters extracted, connection metadata extracted, drill paths extracted
- [x] 5.2 Write failing test: non-`<datasource>` root raises `TableauParseError`
- [x] 5.3 Write failing test: extracted `DatasourceInventory` has correct `name` and `caption` from the `<datasource>` element attributes

## 6. TDS Extraction — Implementation

- [x] 6.1 Add `extract_datasource_file(doc: TableauDocument) → DatasourceInventory` to `src/tableau_migrate/inventory/extractor.py`
- [x] 6.2 Verify all tests from 5.1–5.3 pass (GREEN)

## 7. Caption-Based Merge — Tests

- [x] 7.1 Write failing tests for `merge_tds_into_workbook()` in `tests/unit/test_tds_merge.py`: matching caption replaces stub, unmatched workbook datasource kept with warning, unmatched TDS datasource produces warning, workbook `name` preserved after merge
- [x] 7.2 Write failing test: worksheets and dashboards preserved from workbook after merge
- [x] 7.3 Write failing test: datasource with `caption=None` not matched
- [x] 7.4 Write failing test: merge is deterministic (same input → same output)

## 8. Caption-Based Merge — Implementation

- [x] 8.1 Create `src/tableau_migrate/inventory/merge.py` with `merge_tds_into_workbook(wb, tds_datasources) → WorkbookInventory`
- [x] 8.2 Verify all tests from 7.1–7.4 pass (GREEN)

## 9. NormalizedSemanticLayer Rename — Tests

- [x] 9.1 Update all existing tests referencing `NormalizedWorkbook` to use `NormalizedSemanticLayer` (mechanical rename)
- [x] 9.2 Write failing test: `NormalizedSemanticLayer` accepts `source_type` field with values `"workbook"`, `"datasource"`, `"combined"`; defaults to `"workbook"`
- [x] 9.3 Write failing test: `normalize_inventory()` with TDS-only input (empty worksheets/dashboards) produces `NormalizedSemanticLayer` with `source_type="datasource"`

## 10. NormalizedSemanticLayer Rename — Implementation

- [x] 10.1 Rename `NormalizedWorkbook` → `NormalizedSemanticLayer` in `src/tableau_migrate/semantic/models.py`, add `source_type` field
- [x] 10.2 Update `src/tableau_migrate/semantic/normalize.py`: return type, function signature, accept optional `source_type` parameter
- [x] 10.3 Update `src/tableau_migrate/semantic/graph.py`: `build_graph()` parameter type
- [x] 10.4 Update `src/tableau_migrate/lookml/writer.py`: `write_lookml_project()` parameter type
- [x] 10.5 Update `src/tableau_migrate/agent/phases.py`: deserialize as `NormalizedSemanticLayer`
- [x] 10.6 Update `src/tableau_migrate/agent/tools.py` and any other references
- [x] 10.7 Verify all tests from 9.1–9.3 pass (GREEN)

## 11. Ingest Phase Integration — Tests

- [x] 11.1 Write failing test in `tests/unit/test_ingest_phase_folder.py`: folder input with both TWB+TDS produces merged `NormalizedSemanticLayer` with `source_type="combined"`
- [x] 11.2 Write failing test: folder input with TWB-only produces `source_type="workbook"` with warning
- [x] 11.3 Write failing test: folder input with TDS-only produces `source_type="datasource"` with warning
- [x] 11.4 Write failing test: single file path (backward compat) still works as `source_type="workbook"`

## 12. Ingest Phase Integration — Implementation

- [x] 12.1 Update `run_ingest_phase()` in `src/tableau_migrate/agent/phases.py`: detect file vs directory, call discovery, load both files, merge if both present, pass `source_type` to normalizer
- [x] 12.2 Update `read_twb_file()` in `src/tableau_migrate/agent/tools.py` or add `read_tableau_folder()` tool
- [x] 12.3 Verify all tests from 11.1–11.4 pass (GREEN)

## 13. Full Test Suite Verification

- [x] 13.1 Run `pytest tests/unit/ -x --tb=short` — all pass
- [x] 13.2 Run `pytest tests/integration/ -x --tb=short -k "not llm"` — all pass
- [ ] 13.3 Manual smoke test: create a folder with a TWB + TDS fixture, run the pipeline, verify merged output
