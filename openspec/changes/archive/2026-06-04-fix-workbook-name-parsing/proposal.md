## Why

The workbook name is extracted from the `<workbook source-build="...">` XML attribute, which contains the Tableau application version string (e.g. `"2023.1.0"`), not the workbook identity. Every workbook built with the same Tableau version produces the same `name`/`label`, making it impossible to distinguish workbooks downstream. The correct name should be derived from the `.twb` filename (already available via `doc.source_path`), with a `caption` attribute override if present.

## What Changes

- Fix `extract_inventory()` in `extractor.py` to derive `workbook_name` from `doc.source_path` (file stem) instead of `root.get("source-build")`.
- Prefer `root.get("caption")` when present as a higher-priority override.
- Add regression tests covering both `.twb` filename derivation and `caption` override scenarios.

## Capabilities

### New Capabilities

_(none)_

### Modified Capabilities

- `workbook-inventory`: The workbook name extraction requirement changes — name must come from the filename or caption, not from the `source-build` version attribute.

## Impact

- **Code**: `src/tableau_migrate/inventory/extractor.py` line 37 (single-line fix site).
- **Downstream**: `normalize.py` receives a real workbook name — no changes needed there.
- **Tests**: Existing tests that call `extract_inventory` on fixture files will now get filename-derived names instead of `"2023.1.0"`. Assertions that depend on the exact workbook name value may need updating.
- **No new dependencies.**
