## 1. Shared aggregate detection regex

- [x] 1.1 Write tests for an `_has_aggregate_function(sql: str) -> bool` helper: matches SUM, COUNT, AVG, MIN, MAX, COUNT_DISTINCT followed by `(`; does not match bare column names like `summary`
- [x] 1.2 Implement `_has_aggregate_function` with a shared `_AGG_FUNCTION_RE` regex constant (place in a shared location importable by renderer, baseline, and validator)

## 2. Renderer fix — force measure for aggregate SQL

- [x] 2.1 Write tests for `_render_calculated_field` with a dimension-role field whose SQL contains SUM — expect `measure:` block output
- [x] 2.2 Write tests for `_render_calculated_field` with a dimension-role field whose SQL has no aggregates — expect `dimension:` block (no regression)
- [x] 2.3 Update `_render_calculated_field` in `lookml/renderer.py` to check `_has_aggregate_function(sql)` and override role to `"measure"` when true
- [x] 2.4 Verify all existing renderer tests pass

## 3. Baseline builder fix — override lookml_type for aggregates

- [x] 3.1 Write tests for `build_deterministic_baseline` with a `calculated_dimension` field whose translated SQL contains SUM — expect `lookml_type="measure"` and `measure_type="number"`
- [x] 3.2 Update `_build_field_dict` (or surrounding logic) in `agent/baseline.py` to check for aggregates in `sql` and override `lookml_type` to `"measure"` with `measure_type="number"`

## 4. Validation check — detect aggregates in dimension blocks

- [x] 4.1 Write tests for `check_no_aggregates_in_dimensions(output_dir)` in `validation/checks.py`: fails on dimension with SUM, passes on measure with SUM, passes on dimension without aggregates
- [x] 4.2 Implement `check_no_aggregates_in_dimensions` — parse LookML files, find `dimension:` blocks, check their `sql:` lines for aggregate patterns
- [x] 4.3 Wire `check_no_aggregates_in_dimensions` into `run_validation` in `validation/runner.py`

## 5. Agent validator — detect aggregates in validate_lookml_syntax

- [x] 5.1 Write tests for `validate_lookml_syntax` with dimension containing SUM — expect error in result
- [x] 5.2 Update `validate_lookml_syntax` in `agent/tools.py` to detect aggregate functions in dimension blocks and add to errors list

## 6. Regression verification

- [x] 6.1 Run the full test suite and verify no regressions
- [x] 6.2 Verify the `workbook_with_calculations.twb` fixture's `Profit Ratio` field (SUM/SUM with role=measure) still renders as a measure
