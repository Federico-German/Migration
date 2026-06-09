## 1. Fix Multi-Datasource Field Attribution (HR-001, HR-002, HR-004)

- [x] 1.1 RED: Write tests for per-datasource field tracking in `WorksheetInventory` — test that `fields_by_datasource` dict maps datasource names to their field lists, and `used_fields` returns the union. Target: `tests/unit/test_inventory_models.py`
- [x] 1.2 GREEN: Add `fields_by_datasource: Dict[str, List[FieldRef]]` to `WorksheetInventory` in `src/tableau_migrate/inventory/models.py`. Make `used_fields` a computed property returning the flat union of all values, preserving backward compatibility.
- [x] 1.3 RED: Write tests for `_extract_worksheets` populating `fields_by_datasource` from multiple `<datasource-dependencies>` elements — test with XML containing two datasource dependencies, verify fields are attributed correctly. Target: `tests/unit/test_extractor.py`
- [x] 1.4 GREEN: Update `_extract_worksheets` in `src/tableau_migrate/inventory/extractor.py` to build `fields_by_datasource` dict by iterating each `<datasource-dependencies>` element and recording the datasource name alongside its columns.
- [x] 1.5 RED: Write tests for `_backfill_fields_from_worksheets` using per-datasource provenance — test that fields from datasource A are only backfilled to A, not B. Include a test verifying the Parameters datasource does not receive main datasource fields. Target: `tests/unit/test_extractor.py`
- [x] 1.6 GREEN: Update `_backfill_fields_from_worksheets` in `src/tableau_migrate/inventory/extractor.py` to iterate `fields_by_datasource` instead of the flat `used_fields` list, backfilling each field only to its owning datasource.
- [x] 1.7 REFACTOR: Run all existing extractor tests against superstore, salesforce, and edge-case fixtures to verify no regressions. Fix any broken tests caused by the model change.

## 2. Fix Parameter lookml_type (HR-005)

- [x] 2.1 RED: Write test asserting `_build_parameter_field_dict` returns `lookml_type="parameter"` (not `"dimension"`). Target: `tests/unit/test_deterministic_baseline.py`
- [x] 2.2 GREEN: Change `"lookml_type": "dimension"` to `"lookml_type": "parameter"` in `_build_parameter_field_dict` at `src/tableau_migrate/agent/baseline.py:349`.
- [x] 2.3 RED: Write test asserting `build_result()` maps `lookml_type="parameter"` to `target_lookml_object="parameter"`, `classification="parameter"`, `status="mapped"` in field_mappings. Target: `tests/unit/test_cli.py`
- [x] 2.4 GREEN: Update `build_result()` in `src/tableau_migrate/cli.py` to handle `"parameter"` type — ensure the status logic maps it to `"mapped"`.
- [x] 2.5 RED: Write test verifying the renderer still emits `parameter:` blocks correctly when `lookml_type="parameter"` (no regression from the metadata change). Target: `tests/unit/test_renderer.py`
- [x] 2.6 GREEN: Verify renderer path — `is_parameter` flag drives rendering, `lookml_type` is metadata only. Update renderer if any code path reads `lookml_type` for parameter logic.
- [x] 2.7 REFACTOR: Verify `EnrichedSemanticModel` schema accepts `lookml_type="parameter"` as a valid string. Update `FieldSchema` type hint if needed in `src/tableau_migrate/agent/schemas.py`.

## 3. Extract Bin Calculation Metadata (HR-003)

- [x] 3.1 RED: Write tests for `CalculatedFieldInventory` with new bin attrs (`calculation_class`, `bin_size`, `bin_size_parameter`, `bin_peg`). Test static bin, dynamic bin, and non-bin cases. Target: `tests/unit/test_inventory_models.py`
- [x] 3.2 GREEN: Add optional fields to `CalculatedFieldInventory` in `src/tableau_migrate/inventory/models.py`: `calculation_class: Optional[str] = None`, `bin_size: Optional[float] = None`, `bin_size_parameter: Optional[str] = None`, `bin_peg: Optional[float] = None`.
- [x] 3.3 RED: Write tests for extractor capturing `class`, `size`, `size-parameter`, `peg` from `<calculation>` XML elements. Target: `tests/unit/test_extractor.py`
- [x] 3.4 GREEN: Update `_extract_datasources` in `src/tableau_migrate/inventory/extractor.py` to read `calc_el.get("class")`, `calc_el.get("size")`, `calc_el.get("size-parameter")`, `calc_el.get("peg")` and pass them to `CalculatedFieldInventory`.
- [x] 3.5 RED: Write tests for `NormalizedField` carrying bin metadata through normalization. Target: `tests/unit/test_normalize.py`
- [x] 3.6 GREEN: Add `calculation_class`, `bin_size`, `bin_size_parameter`, `bin_peg` to `NormalizedField` in `src/tableau_migrate/semantic/models.py`. Update `_normalize_datasources` in `src/tableau_migrate/semantic/normalize.py` to propagate these fields from `CalculatedFieldInventory`.
- [x] 3.7 REFACTOR: Ensure existing normalization tests pass. Verify `NormalizedWorkbook` serialization round-trips bin metadata.

## 4. Render Bin Fields in LookML (HR-003 continued)

- [x] 4.1 RED: Write tests for static bin rendering as `type: tier` with computed `tiers:` list. Target: `tests/unit/test_renderer.py`
- [x] 4.2 GREEN: Add `_render_bin_field` function in `src/tableau_migrate/lookml/renderer.py` that emits `type: tier` with `tiers:` computed from `bin_size` and `bin_peg`, capped at 20 entries.
- [x] 4.3 RED: Write tests for dynamic bin rendering with `{% parameter %}` liquid SQL. Target: `tests/unit/test_renderer.py`
- [x] 4.4 GREEN: Extend `_render_bin_field` to emit `type: number` with `FLOOR(... / {% parameter %}) * {% parameter %}` for parameter-driven bins.
- [x] 4.5 RED: Write tests for `build_deterministic_baseline` handling bin fields — static bin produces tier metadata, dynamic bin produces liquid SQL. Target: `tests/unit/test_deterministic_baseline.py`
- [x] 4.6 GREEN: Update `build_deterministic_baseline` in `src/tableau_migrate/agent/baseline.py` to detect `calculation_class="bin"` and emit appropriate `FieldSchema` dicts with bin-specific SQL and metadata.
- [x] 4.7 RED: Write test that `_render_field` dispatches to `_render_bin_field` when bin metadata is present. Target: `tests/unit/test_renderer.py`
- [x] 4.8 GREEN: Wire `_render_field` in `src/tableau_migrate/lookml/renderer.py` to call `_render_bin_field` when `NormalizedField.calculation_class == "bin"`.
- [x] 4.9 REFACTOR: Verify all renderer tests pass, including existing superstore and edge-case fixtures.

## 5. Improve Measure-Type Inference (HR-006)

- [x] 5.1 RED: Write test for `FieldRef` with `derivation` attribute. Target: `tests/unit/test_inventory_models.py`
- [x] 5.2 GREEN: Add `derivation: Optional[str] = None` to `FieldRef` in `src/tableau_migrate/inventory/models.py`.
- [x] 5.3 RED: Write tests for extractor capturing `derivation` from worksheet `<column>` elements. Target: `tests/unit/test_extractor.py`
- [x] 5.4 GREEN: Update `_extract_worksheets` in `src/tableau_migrate/inventory/extractor.py` to read `col_el.get("derivation")` and set it on `FieldRef`.
- [x] 5.5 RED: Write tests for `_backfill_fields_from_worksheets` enriching existing fields with `derivation` when the field's `aggregation` is `None`. Target: `tests/unit/test_extractor.py`
- [x] 5.6 GREEN: Update `_backfill_fields_from_worksheets` to set `aggregation` from worksheet `derivation` when the datasource field's `aggregation` is `None`.
- [x] 5.7 RED: Write tests for `_infer_measure_type` with derivation-based aggregation signal (`Avg` → `average`, `Sum` → `sum`, etc.). Target: `tests/unit/test_deterministic_baseline.py`
- [x] 5.8 GREEN: Verify existing `_infer_measure_type` Tier 1 already handles the propagated aggregation values. No code change expected if Tier 1 mapping covers derivation values. Add mappings to `_AGGREGATION_TO_MEASURE_TYPE` if needed.

## 6. Regression and Integration Verification

- [x] 6.1 Run full unit test suite: `make test-unit` — all tests must pass.
- [x] 6.2 Run existing fixture-based tests against superstore, salesforce, and edge-case workbooks to verify no regressions in generated LookML or field_mapping.csv.
- [x] 6.3 Verify the HR Attrition workbook produces correct output: `parameters.view.lkml` contains only the parameter block, `field_mapping.csv` has 35 unique rows, bin dimensions use `type: tier` or dynamic SQL, and no Calculation_ stubs appear in the parameters view.
