## Why

When a field name appears more than once in a Tableau formula (e.g., `IF [Profit] > 0 THEN 1 ELSEIF [Profit] = 0 THEN 0 END`), `_extract_field_references` returns a list with duplicate entries — one per occurrence in the string — rather than a deduplicated set. Because `referenced_fields` represents a dependency relationship (which fields does this formula depend on?), duplicates are semantically wrong and propagate silently into `CalculatedFieldInventory`, `NormalizedField`, and the semantic graph edge builder.

This is BUG-007 (P2 — Medium), confirmed persistent across all runs.

## What Changes

- **Deduplicate `_extract_field_references` output** in `inventory/extractor.py` so that each field reference appears at most once, preserving first-occurrence order.
- **Add a unit test** for `_extract_field_references` directly, covering the multi-occurrence case.
- **Add higher-level regression tests** for `profit_status` and `order_value_tier` from the bug report.

## Capabilities

### Modified Capabilities
- `workbook-inventory`: `CalculatedFieldInventory.referenced_fields` now contains a deduplicated list of field dependencies, not occurrence counts.

## Impact

- **Extractor**: `_extract_field_references` in `inventory/extractor.py` — one-line change.
- **Models**: No change — `referenced_fields: List[str]` type stays valid; a deduplicated list is still a list.
- **Normalizer / Graph**: Downstream consumers are unaffected; duplicate edges were never added by `graph.py` (it checks `ref_id != field.id`), but duplicate entries are now prevented at source.
- **Tests**: `tests/unit/test_inventory.py` — new targeted tests for the deduplication behavior.
