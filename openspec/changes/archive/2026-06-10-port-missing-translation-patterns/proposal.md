## Why

The deterministic translation engine in `calculations/translator.py` handles 14 formula patterns but is missing several common Tableau functions that v1 supported: simple aggregations (`SUM`, `AVG`, `COUNTD`), string functions (`UPPER`, `LOWER`, `TRIM`, `LEN`, `REPLACE`), date constants/functions (`TODAY()`, `NOW()`, `DATEPART`), null-handling (`ZN`, `ISNULL`, `IFNULL`), and the composite `ZN(AGG([field]))` pattern. These gaps cause common formulas to fall through to LLM or `needs_human_review`, wasting tokens and slowing migrations.

## What Changes

- Add ~15 new regex patterns to `calculations/translator.py` covering five groups:
  - **Simple aggregations:** `SUM([f])` → `SUM(f)`, `AVG([f])` → `AVG(f)`, `COUNTD([f])` → `COUNT(DISTINCT f)`, `MIN`, `MAX`, `COUNT`
  - **String functions:** `UPPER` → `UPPER`, `LOWER` → `LOWER`, `TRIM` → `TRIM`, `LEN` → `LENGTH`, `REPLACE` → `REPLACE` (with quote conversion)
  - **Date functions:** `TODAY()` → `CURRENT_DATE()`, `NOW()` → `CURRENT_TIMESTAMP()`, `DATEPART('part', [f])` → `EXTRACT(PART FROM f)`
  - **Null-handling:** `ZN([f])` → `COALESCE(f, 0)`, `ISNULL([f])` → `f IS NULL`, `IFNULL([f], val)` → `COALESCE(f, val)`
  - **Wrapped null safety:** `ZN(AGG([f]))` → `COALESCE(AGG(f), 0)` (composite pattern, matched before simple `ZN`)
- Update `docs/SUPPORTED_CALCULATIONS.md` with the new patterns
- No changes to classification, renderer, or baseline — the translator contract (`TranslationResult`) is unchanged

### Non-goals

- No changes to the LLM fallback path
- No changes to classification rules — fields already classify correctly; they just fall through in the translator
- No new LookML rendering logic — existing `_has_aggregate_function()` promotion and `_tableau_refs_to_lookml()` handle the new SQL shapes
- No support for nested/composed patterns beyond `ZN(AGG(...))` (e.g., `UPPER(LEFT(...))` stays LLM territory)

## Capabilities

### New Capabilities
- `extended-formula-translation`: Deterministic translation of simple aggregations, string/date/null functions, and wrapped null-safety patterns

### Modified Capabilities
- `calculation-translation`: Extend the supported formula subset with the new patterns (add scenarios for each group)

## Impact

- **Code:** `src/tableau_migrate/calculations/translator.py` (~150 lines of new patterns)
- **Tests:** `tests/unit/` — new test file for extended patterns (~250 lines, TDD)
- **Docs:** `docs/SUPPORTED_CALCULATIONS.md` — add sections for new patterns
- **Dependencies:** None — pure regex additions
- **Risk:** Low — new patterns are inserted before the LLM fallback; existing patterns are untouched; regression tests already exist
