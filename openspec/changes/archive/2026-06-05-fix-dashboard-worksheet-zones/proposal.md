## Why

All dashboards are extracted with an empty `worksheet_names` list. The worksheet-to-dashboard relationship is completely absent from the output, making the semantic model unable to answer which sheets belong to which dashboard.

The root cause is in `_extract_dashboards()` — the code checks `zone_el.get("type") == "worksheet"`, which only matches the simplified/legacy TWB format (`<zone type='worksheet' ...>`). Real Tableau Desktop workbooks (2020+) use a different convention: worksheet zones have a `name` attribute matching a known worksheet but carry **no** `type` or `type-v2` attribute at all. Non-worksheet zones (filters, text, titles, color legends, layout containers) are distinguished by having a `type-v2` attribute.

## What Changes

- Fix the zone-matching predicate in `_extract_dashboards()` in `extractor.py` to handle both formats:
  1. **Legacy**: `type="worksheet"` (keeps backward compat with existing fixture).
  2. **Modern**: zone has a `name` matching a known worksheet AND no `type-v2` attribute.
- Add regression tests against the Salesforce fixture (real Tableau Desktop output) to cover the modern zone format.

## Capabilities

### New Capabilities

_(none)_

### Modified Capabilities

- `workbook-inventory`: The "Worksheet-to-dashboard usage is recorded" requirement now correctly handles modern `type-v2` zone format in addition to legacy `type='worksheet'`.

## Impact

- **Code**: `src/tableau_migrate/inventory/extractor.py`, `_extract_dashboards()` — ~3-line change to the zone-matching condition (lines 208–209).
- **Downstream**: `normalize.py` already reads `db.worksheets` correctly — no changes needed.
- **Tests**: Existing `test_worksheet_to_dashboard_usage_edges` (simple fixture, legacy format) remains valid. New tests against Salesforce fixture verify the modern format.
- **No new dependencies.**
