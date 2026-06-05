## 1. Fixture (prerequisite)

- [x] 1.1 Create `tests/fixtures/workbook_with_drill_paths.twb` — a minimal TWB XML containing one datasource with two `<drill-path>` entries (`Location`: Region → State → City; `Product`: Category → Sub-Category → Product Name) and at least one measure column

## 2. Inventory models and extraction (RED → GREEN)

- [x] 2.1 Add `test_drill_paths_extracted_from_datasource` in `tests/unit/test_inventory.py` — parse the new fixture, assert `datasource.drill_paths` has 2 entries with correct names and field lists (RED)
- [x] 2.2 Add `test_drill_path_fields_preserve_order` — assert field order within each drill-path matches the XML order (RED)
- [x] 2.3 Add `test_datasource_without_drill_paths_has_empty_list` — existing fixture produces `drill_paths == []` (RED)
- [x] 2.4 Add `DrillPathInventory` model to `inventory/models.py` (name, fields)
- [x] 2.5 Add `drill_paths: List[DrillPathInventory]` field to `DatasourceInventory` with `default_factory=list`
- [x] 2.6 Implement `<drill-paths>` parsing in `_extract_datasources()` in `inventory/extractor.py`
- [x] 2.7 Verify tests 2.1–2.3 go GREEN; verify no regressions in existing inventory tests

## 3. Semantic normalization (RED → GREEN)

- [x] 3.1 Add `test_drill_paths_normalized_to_snake_case` in `tests/unit/test_normalization.py` — normalize a `WorkbookInventory` built from the fixture, assert `datasource.hierarchies` has 2 entries, field names are snake_case (RED)
- [x] 3.2 Add `test_hierarchy_label_preserves_original_name` — assert `hierarchy.label == "Location"` (RED)
- [x] 3.3 Add `test_unknown_drill_path_field_emits_warning` — a drill-path referencing a field not in the datasource columns produces a warning in `normalized.warnings` (RED)
- [x] 3.4 Add `NormalizedHierarchy` model to `semantic/models.py` (name, label, field_names)
- [x] 3.5 Add `hierarchies: List[NormalizedHierarchy]` field to `NormalizedDatasource` with `default_factory=list`
- [x] 3.6 Implement hierarchy normalization in `_normalize_datasources()` in `semantic/normalize.py`
- [x] 3.7 Verify tests 3.1–3.3 go GREEN; verify no regressions in existing normalization tests

## 4. LookML rendering — `set:` blocks (RED → GREEN)

- [x] 4.1 Add `test_render_view_emits_set_blocks` in `tests/unit/test_lookml_generation.py` — render a `NormalizedDatasource` with two hierarchies, assert the output contains `set: location_drill {` and `set: product_drill {` with correct `fields:` lists (RED)
- [x] 4.2 Add `test_render_view_no_set_blocks_when_no_hierarchies` — render existing fixture datasource, assert no `set:` appears in output (RED — confirms no regression)
- [x] 4.3 Add `test_set_blocks_positioned_before_fields` — assert `set:` blocks appear before the first `dimension:` or `measure:` in the rendered view (RED)
- [x] 4.4 Implement `set:` block rendering in `render_view()` in `lookml/renderer.py`
- [x] 4.5 Verify tests 4.1–4.3 go GREEN

## 5. LookML rendering — `drill_fields` on measures (RED → GREEN)

- [x] 5.1 Add `test_measures_get_drill_fields_when_hierarchies_present` — render a datasource with a measure and two hierarchies, assert the measure block contains `drill_fields: [location_drill*, product_drill*]` (RED)
- [x] 5.2 Add `test_no_drill_fields_when_no_hierarchies` — render existing fixture, assert no `drill_fields` line appears (RED — confirms no regression)
- [x] 5.3 Add `test_dimensions_do_not_get_drill_fields` — assert non-measure fields have no `drill_fields` line (RED)
- [x] 5.4 Implement `drill_fields` emission in the measure rendering path in `lookml/renderer.py`
- [x] 5.5 Verify tests 5.1–5.3 go GREEN; run full unit test suite, zero regressions

## 6. Integration verification

- [x] 6.1 Run `pytest tests/unit/test_inventory.py tests/unit/test_normalization.py tests/unit/test_lookml_generation.py -v` — all new and existing tests pass
- [x] 6.2 Run `pytest tests/` — full suite green
