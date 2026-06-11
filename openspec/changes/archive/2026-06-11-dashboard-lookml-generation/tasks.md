## 1. Mark Type Extraction (workbook-inventory spec)

- [x] 1.1 RED: Write tests for `mark_type` field on `WorksheetInventory` — assert `mark_type` attribute exists and is `Optional[str]` with default `None` (`tests/unit/test_inventory_models.py` or new test file)
- [x] 1.2 GREEN: Add `mark_type: Optional[str] = None` to `WorksheetInventory` in `src/tableau_migrate/inventory/models.py`
- [x] 1.3 RED: Write tests for mark type extraction in `_extract_worksheets()` — assert Bar, Pie, Automatic, missing `<mark>`, and missing `class` attribute scenarios using XML fixtures (`tests/unit/test_extractor.py`)
- [x] 1.4 GREEN: Extract `<mark class="...">` in `_extract_worksheets()` in `src/tableau_migrate/inventory/extractor.py` — use `ws_el.find('.//mark')` and read the `class` attribute
- [x] 1.5 RED: Write test against HR Attrition fixture asserting known mark types per worksheet (Bar, Pie, Area, Square, Automatic)
- [x] 1.6 GREEN: Verify fixture test passes with no changes (extraction already wired)

## 2. Mark Type Normalization (semantic model pass-through)

- [x] 2.1 RED: Write test asserting `NormalizedWorksheet` has `mark_type: Optional[str]` field (`tests/unit/test_semantic_models.py` or existing)
- [x] 2.2 GREEN: Add `mark_type: Optional[str] = None` to `NormalizedWorksheet` in `src/tableau_migrate/semantic/models.py`
- [x] 2.3 RED: Write test asserting `_normalize_worksheets()` passes `mark_type` through from `WorksheetInventory` to `NormalizedWorksheet` (`tests/unit/test_normalize.py`)
- [x] 2.4 GREEN: Update `_normalize_worksheets()` in `src/tableau_migrate/semantic/normalize.py` to read `mark_type` from the `WorksheetInventory` source and set it on `NormalizedWorksheet`

## 3. Mark Type Mapping (dashboard-lookml-rendering spec)

- [x] 3.1 RED: Write tests for `map_mark_type()` — all entries in the mapping table (Bar→looker_bar, Pie→looker_pie, Area→looker_area, Line→looker_line, Square→looker_grid, Circle→looker_scatter, Text→looker_single_value, Map→looker_geo), case-insensitive, Automatic fallback with comment, None fallback with comment (`tests/unit/test_dashboard_renderer.py`)
- [x] 3.2 GREEN: Create `src/tableau_migrate/lookml/dashboard.py` with `_MARK_TYPE_MAP`, `_FALLBACK_VIZ_TYPE`, and `map_mark_type()` function

## 4. Dashboard LookML Rendering (dashboard-lookml-rendering spec)

- [x] 4.1 RED: Write tests for `render_dashboard()` — dashboard with 3 worksheets produces correct structure (title, layout, elements count), each element has model/explore/type/name/fields, parameter fields excluded, empty worksheets list produces empty elements, unknown worksheet name skipped with warning (`tests/unit/test_dashboard_renderer.py`)
- [x] 4.2 GREEN: Implement `DashboardArtifact` model and `render_dashboard()` in `src/tableau_migrate/lookml/dashboard.py` — build field lookup from datasources, resolve worksheet→explore mapping, emit YAML-style LookML dashboard content
- [x] 4.3 RED: Write test asserting field reference resolution — raw bracket names like `[Attrition]` resolve to qualified `view_name.attrition` in element fields list
- [x] 4.4 GREEN: Implement field resolution logic using `{original_tableau_name → name}` + `{bracket_stripped_label → name}` lookup from `NormalizedDatasource.fields`
- [x] 4.5 REFACTOR: Review render output format, clean up any duplication between field lookup and element rendering

## 5. Writer Integration (lookml-generation spec)

- [x] 5.1 RED: Write test asserting `write_lookml_project()` creates `dashboards/` dir and writes `.dashboard.lkml` files when `NormalizedSemanticLayer.dashboards` is non-empty (`tests/unit/test_lookml_writer.py`)
- [x] 5.2 GREEN: Update `write_lookml_project()` in `src/tableau_migrate/lookml/writer.py` to call `render_dashboard()` and write files to `output/lookml/dashboards/`
- [x] 5.3 RED: Write test asserting no `dashboards/` dir is created when `dashboards` list is empty
- [x] 5.4 GREEN: Ensure the dashboard loop is guarded by `if normalized.dashboards`

## 6. End-to-End Verification

- [x] 6.1 RED: Write integration test loading HR Attrition fixture through full pipeline and asserting a `.dashboard.lkml` file is produced with expected element count (7 worksheets) and known viz types (looker_bar, looker_pie, looker_area, looker_grid)
- [x] 6.2 GREEN: Verify all prior implementations make the integration test pass
- [x] 6.3 Run full test suite (`make test` or `pytest tests/unit/`) to confirm no regressions in existing view/model generation
