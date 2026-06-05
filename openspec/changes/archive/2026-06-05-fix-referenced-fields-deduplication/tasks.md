## 1. Unit tests for `_extract_field_references` (RED)

- [x] 1.1 Add a test `test_extract_field_references_deduplicates_repeated_fields` that calls `_extract_field_references` directly with a formula containing a repeated field (e.g., `IF [Profit] > 0 THEN 1 ELSEIF [Profit] = 0 THEN 0 END`) and asserts the result equals `["[Profit]"]` — one entry, not two
- [x] 1.2 Add a test `test_extract_field_references_preserves_order_of_first_occurrence` with a formula containing multiple distinct fields plus a repeat (e.g., `[A] + [B] + [A]`) and asserts result equals `["[A]", "[B]"]`
- [x] 1.3 Add a test `test_extract_field_references_no_fields` with a literal formula (e.g., `1 + 2`) and asserts result equals `[]`

## 2. Regression tests at inventory level (RED)

- [x] 2.1 Add a test `test_profit_status_referenced_fields_deduplicated` that builds a `CalculatedFieldInventory` (or calls `_extract_field_references`) with the `profit_status` formula from the bug report and asserts `referenced_fields == ["[Profit]"]`
- [x] 2.2 Add a test `test_order_value_tier_referenced_fields_deduplicated` that does the same for the `order_value_tier` formula and asserts `referenced_fields == ["[Sales]"]`

## 3. Fix `_extract_field_references` (GREEN)

- [x] 3.1 Update `_extract_field_references` in `inventory/extractor.py` to wrap the list comprehension with `list(dict.fromkeys(...))` so duplicates are removed while preserving first-occurrence order
- [x] 3.2 Verify all tests from tasks 1 and 2 now pass (GREEN)
- [x] 3.3 Verify existing tests in `tests/unit/test_inventory.py` still pass (no regressions)
