## Context

The translator (`calculations/translator.py`) has deterministic regex handlers for simple `IF/THEN/ELSE/END` (`_IF_THEN_ELSE_RE`), `IIF(...)`, and `CASE/WHEN/END`. None of these handle Tableau's multi-branch `IF/ELSEIF/.../ELSE/END` syntax. When unmatched, formulas fall through to the LLM fallback (if enabled) or return `needs_human_review`. The LLM in the generate phase then sees `formula` with `sql: null` and produces invalid SQL containing `ELSEIF`.

The validator (`agent/tools.py` `validate_lookml_syntax`) checks brace balance, `;;` terminators, known types, and aggregates in dimensions — but has no check for invalid SQL keywords in `sql:` expressions.

## Goals / Non-Goals

**Goals:**
- Deterministically translate `IF/ELSEIF/.../ELSE/END` (any number of ELSEIF branches) to `CASE WHEN/.../WHEN/.../ELSE/END`.
- Add a validation safety net for Tableau-specific keywords in SQL blocks.

**Non-Goals:**
- Nested IF support (IF inside an ELSEIF branch value).
- Prompt engineering for the LLM fallback.

## Decisions

### Decision 1: Iterative regex tokenizer, not a single regex

A single regex for variable-count ELSEIF branches is fragile. Instead, use a two-step approach:

1. **Gate regex**: detect `IF ... ELSEIF ... END` shape (simple check for `ELSEIF` keyword between `IF` and `END`).
2. **Iterative parser**: split the body into branches by tokenizing `IF/ELSEIF/ELSE/END` keywords, then translate each branch to a `WHEN ... THEN` clause.

This reuses the existing `_translate_condition` and `_translate_value` helpers.

**Alternatives considered:**
- Single complex regex with repeated groups — Python `re` doesn't support variable-length captures; would need `regex` package or manual findall, which is effectively the same as tokenizing.
- Full parser (PLY/lark) — overkill for this pattern; the translator is regex-based throughout.

### Decision 2: Place handler before simple IF/THEN/ELSE

The multi-branch handler must be checked **before** `_IF_THEN_ELSE_RE` in `translate_formula()`, because the simple regex's `(.+?)` for the ELSE group could partially match an ELSEIF body and produce wrong results.

### Decision 3: Validate SQL blocks for Tableau keywords

Add a lightweight check in `validate_lookml_syntax` that scans `sql:` expressions for `ELSEIF` (and potentially `ENDIF`, `ELSEIF`, other Tableau-only keywords). This catches any future case where the LLM emits Tableau syntax in SQL.

**Alternatives considered:**
- Full SQL parser — too heavy; a keyword scan is sufficient for this class of bug.
- Prompt-only fix — unreliable; deterministic validation is safer.

## Data Flow

```
Tableau formula: IF [x] >= 0.15 THEN "Strong" ELSEIF [x] >= 0 THEN "Adequate" ELSE "Weak" END
                                        │
                                        ▼
                           ┌─────────────────────────┐
                           │  translator.py           │
                           │  NEW: _translate_if_     │
                           │  elseif_else()           │
                           │                          │
                           │  1. Gate: has ELSEIF?    │
                           │  2. Tokenize branches    │
                           │  3. Build CASE/WHEN      │
                           └────────────┬─────────────┘
                                        │
                                        ▼
                           CASE WHEN x >= 0.15 THEN 'Strong'
                                WHEN x >= 0 THEN 'Adequate'
                                ELSE 'Weak' END
                                        │
                                        ▼
                           ┌─────────────────────────┐
                           │ baseline.py / renderer   │
                           │ sql_candidate is valid   │
                           │ → emitted in LookML      │
                           └────────────┬─────────────┘
                                        │
                                        ▼
                           ┌─────────────────────────┐
                           │ validate_lookml_syntax   │
                           │ NEW: check for ELSEIF    │
                           │ in sql: blocks           │
                           │ → safety net (belt+      │
                           │   suspenders)            │
                           └──────────────────────────┘
```

## Risks / Trade-offs

- **Nested conditionals**: The iterative tokenizer does not handle IF inside branch values (e.g., `IF a THEN IF b THEN x ELSE y END ELSEIF ...`). These will still fall through to LLM/human review. This is acceptable — nested IFs are rare and complex enough to warrant LLM handling.
- **False positive in validator**: A field description or comment containing "ELSEIF" could trigger the keyword check. → Scope the check to `sql:` expressions only, not the entire block.
