## 1. Inventory Model: Extract aggregation attribute

- [x] 1.1 RED: Write tests that `FieldRef` and `CalculatedFieldInventory` accept an `aggregation` optional field
- [x] 1.2 GREEN: Add `aggregation: Optional[str] = None` to `FieldRef` and `CalculatedFieldInventory` in `inventory/models.py`
- [x] 1.3 RED: Write tests that `extractor.py` populates `aggregation` from `<column aggregation="...">` and defaults to `None` when absent
- [x] 1.4 GREEN: Update `extractor.py` to read `aggregation` attribute from `<column>` elements
- [x] 1.5 RED: Write tests that `NormalizedField` carries `aggregation` through normalization
- [x] 1.6 GREEN: Add `aggregation: Optional[str] = None` to `NormalizedField` in `semantic/models.py` and propagate in `normalize.py`

## 2. Caption-first naming for calculated fields

- [x] 2.1 RED: Write test that a calculated field with `caption="Profit Ratio"` normalizes to `profit_ratio` (not `calculation_...`)
- [x] 2.2 RED: Write test that a calculated field with `caption=None` falls back to normalizing `.name`
- [x] 2.3 GREEN: Update `normalize.py` `_normalize_datasources()` to use `c.caption or c.name` for calculated field collision resolution input and label assignment

## 3. Smarter measure-type inference

- [x] 3.1 RED: Write test that `_infer_measure_type(datatype="integer", aggregation="Count")` returns `"count"`
- [x] 3.2 RED: Write test that `_infer_measure_type(datatype="real", aggregation="Avg")` returns `"average"`
- [x] 3.3 RED: Write test that `_infer_measure_type(datatype="integer", aggregation=None, name="order_count")` returns `"count"` (name heuristic)
- [x] 3.4 RED: Write test that `_infer_measure_type(datatype="real", aggregation=None, name="avg_discount")` returns `"average"` (name heuristic)
- [x] 3.5 RED: Write test that `_infer_measure_type(datatype="integer", aggregation=None, name="sales")` returns `"sum"` (datatype fallback)
- [x] 3.6 GREEN: Refactor `_infer_measure_type` in `baseline.py` to accept `aggregation` and `name` params, implement three-tier logic
- [x] 3.7 Update `map_category_to_lookml` to pass `aggregation` and `name` to `_infer_measure_type`
- [x] 3.8 Update `_MEASURE_TYPE_MAP` in `renderer.py` to use the same three-tier inference (or call shared function)

## 4. Primary key detection

- [x] 4.1 RED: Write test that a view with field `id` (dimension, integer) gets `primary_key: True`
- [x] 4.2 RED: Write test that a view with `order_id` (dimension, integer) but no `id` gets `order_id` as PK
- [x] 4.3 RED: Write test that a view with `order_id` (measure, integer) does NOT get PK
- [x] 4.4 RED: Write test that a view with no `*_id` fields gets no PK
- [x] 4.5 RED: Write test that when multiple `*_id` fields exist, the shortest name wins
- [x] 4.6 GREEN: Implement `_detect_primary_key(field_schemas: list[dict]) -> Optional[str]` in `baseline.py`
- [x] 4.7 Wire `_detect_primary_key` into `build_deterministic_baseline` after building field_schemas, setting the winner's `primary_key` to `True`

## 5. Expanded formula translation — IIF and CASE/WHEN

- [x] 5.1 RED: Write test that `IIF([Sales] > 0, "Yes", "No")` translates to CASE WHEN with status `supported`
- [x] 5.2 RED: Write test that `IIF([Status] = "Active", 1, 0, -1)` handles the null_value parameter
- [x] 5.3 RED: Write test that `CASE [Region] WHEN "East" THEN 1 WHEN "West" THEN 2 ELSE 0 END` translates correctly
- [x] 5.4 RED: Write test that `CASE [Status] WHEN "Active" THEN 1 WHEN "Inactive" THEN 0 END` works without ELSE
- [x] 5.5 GREEN: Add `_IIF_RE` regex and handler to `translator.py`
- [x] 5.6 GREEN: Add `_CASE_WHEN_RE` regex and handler to `translator.py`

## 6. Expanded formula translation — date functions

- [x] 6.1 RED: Write test that `DATEADD('month', 1, [Order Date])` translates with status `supported`
- [x] 6.2 RED: Write test that `DATEDIFF('day', [Order Date], [Ship Date])` translates with status `supported`
- [x] 6.3 GREEN: Add `_DATEADD_RE` and `_DATEDIFF_RE` regexes and handlers to `translator.py`

## 7. Expanded formula translation — string and math functions

- [x] 7.1 RED: Write test that `CONTAINS([Customer Name], "Corp")` translates to LIKE pattern
- [x] 7.2 RED: Write test that `LEFT([Product Code], 3)` translates with status `supported`
- [x] 7.3 RED: Write test that `RIGHT([SKU], 4)` translates with status `supported`
- [x] 7.4 RED: Write test that `ROUND([Discount], 2)` translates with status `supported`
- [x] 7.5 GREEN: Add `_CONTAINS_RE`, `_LEFT_RIGHT_RE`, `_ROUND_RE` regexes and handlers to `translator.py`

## 8. Integration verification

- [x] 8.1 Run full test suite — all existing tests must pass
- [x] 8.2 Run `smoke_test.py` against fixture workbooks and verify improved output quality
- [x] 8.3 Update `docs/SUPPORTED_CALCULATIONS.md` with newly supported patterns
- [x] 8.4 Update `docs/EVALUATION.md` P2 items 7–10 with fix status
