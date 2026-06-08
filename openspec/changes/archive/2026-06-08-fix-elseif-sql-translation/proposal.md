## Why

Tableau's `IF/ELSEIF/ELSE/END` multi-branch conditional syntax has no deterministic translation rule in `calculations/translator.py`. The existing `_IF_THEN_ELSE_RE` regex only matches simple two-branch `IF/THEN/ELSE/END`. When a formula like `IF [x] >= 0.15 THEN "Strong" ELSEIF [x] >= 0 THEN "Adequate" ELSE "Weak" END` is encountered, it falls through all deterministic handlers. The baseline builder sets `sql: null`, and the generate-phase LLM attempts translation but emits `CASE WHEN ... ELSEIF ...` — keeping the Tableau-specific `ELSEIF` keyword verbatim. This is invalid SQL in every dialect and causes a parse error at query time in Looker.

Additionally, `validate_lookml_syntax` does not check for invalid SQL keywords like `ELSEIF` inside `sql:` blocks, so the broken output passes validation.

**BUG-018 · ELSEIF in SQL block is invalid (P2)**

## What Changes

- **Add a deterministic translator rule** for `IF/ELSEIF/.../ELSE/END` multi-branch conditionals in `calculations/translator.py`, converting them to `CASE WHEN/.../WHEN/.../ELSE/END`.
- **Add a validation safety net** in `agent/tools.py` `validate_lookml_syntax` that flags Tableau-specific keywords (`ELSEIF`) appearing inside `sql:` blocks.

## Non-goals

- Handling nested IF/ELSEIF (IF inside an ELSEIF branch) — that remains an LLM or human-review case.
- Rewriting the LLM generate prompt — the deterministic fix makes the LLM path unnecessary for this pattern.
- Translating other Tableau-only keywords beyond ELSEIF — can be addressed in future changes.

## Capabilities

### Modified Capabilities
- `formula-translation`: Add deterministic rule for multi-branch `IF/ELSEIF/ELSE/END` → `CASE WHEN/WHEN/ELSE/END`.
- `validation-framework`: Add detection of Tableau-specific keywords in generated SQL blocks.

## Impact

- **Translator**: `calculations/translator.py` gains a new regex and handler for multi-branch IF/ELSEIF.
- **Validator**: `agent/tools.py` `validate_lookml_syntax` gains an invalid-keyword check on `sql:` blocks.
- **Tests**: New unit tests for multi-branch IF translation and validation keyword detection.
