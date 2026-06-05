## Context

`_extract_dashboards()` in `src/tableau_migrate/inventory/extractor.py` iterates `<zone>` elements inside each `<dashboard>` and matches worksheet references with:

```python
if zone_el.get("type") == "worksheet":
```

This works for the simplified test fixture (`simple_workbook.twb`) which uses `<zone type='worksheet' name='...' />`. However, real Tableau Desktop workbooks (confirmed with `salesforce_open_pipeline.twbx`) use a different zone convention:

| Zone kind | Attributes |
|---|---|
| Worksheet embed | `name='...'`, no `type`, no `type-v2` |
| Filter | `name='...'`, `type-v2='filter'`, `param='...'` |
| Text | `type-v2='text'` |
| Title | `type-v2='title'` |
| Color legend | `type-v2='color'` |
| Layout container | `type-v2='layout-basic'` or `type-v2='layout-flow'` |

Worksheet zones are the only zones that have a `name` attribute matching a known worksheet **and** no `type-v2` attribute.

## Goals / Non-Goals

**Goals:**

- Fix the zone predicate to recognize worksheet zones in both legacy and modern TWB formats.
- Add regression test using the Salesforce fixture (real Tableau Desktop output).

**Non-Goals:**

- Refactoring the overall dashboard extraction pipeline.
- Handling zones with `type-v2='viz'` or other future Tableau formats (no evidence of them yet).
- Modifying the normalization layer.

## Decisions

### D1: Dual-predicate zone matching — legacy OR modern

**Decision:** A zone is a worksheet reference if either:
1. `zone_el.get("type") == "worksheet"` (legacy format), OR
2. `zone_el.get("name")` is in `ws_by_name` AND `zone_el.get("type-v2")` is `None` (modern format)

**Rationale:** Condition 1 preserves backward compatibility with the existing simple fixture. Condition 2 matches the pattern observed in real Tableau Desktop output: worksheet zones have a `name` matching a known worksheet and no `type-v2` attribute, while filters/text/titles/legends all carry `type-v2`.

**Alternatives considered:**
- *Only check `name in ws_by_name`*: Would false-positive on filter zones that share a worksheet's name (confirmed: Salesforce fixture has filter zones with `name='Breakdown by Stage'` and `type-v2='filter'`).
- *Check for absence of both `type` and `type-v2`*: Overly restrictive — layout containers also lack `type` but they never have `name` matching a worksheet.

### D2: Fix site is `_extract_dashboards` only

**Decision:** Modify the predicate inside `_extract_dashboards()` at lines 208–209. No other files need changes.

**Rationale:** The normalization layer (`_normalize_dashboards`) already reads `db.worksheets` correctly. The bug is entirely in extraction.

## Risks / Trade-offs

- **Future Tableau format changes** → If Tableau adds `type-v2='worksheet'` in a future version, condition 1 would miss it but condition 2 (name match + no type-v2) would also miss it. Mitigation: when that format appears, extend the predicate. The current fix handles all known real-world formats.
- **False positives from name-only matching** → A zone could have `name='SomeWorksheet'` without `type-v2` but not actually be a worksheet embed. This is theoretically possible but not observed in any fixture. The `ws_by_name` lookup provides a strong guard.
