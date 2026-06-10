## Context

`calculations/translator.py` is the deterministic translation engine that converts Tableau formulas to SQL candidates. It uses a chain of regex matchers: each pattern is tried in order, and the first match produces a `TranslationResult`. If no pattern matches, the formula falls through to the LLM fallback (if enabled) or `needs_human_review`.

The engine currently handles 14 patterns (IF/THEN/ELSE, IIF, CASE/WHEN, DATEADD, DATEDIFF, CONTAINS, LEFT/RIGHT, ROUND, aggregate ratios, string concat, row arithmetic). Five groups of common Tableau functions are missing — simple aggregations, string functions, date functions, null-handling, and the composite `ZN(AGG(...))` pattern.

The renderer at `lookml/renderer.py` already handles the SQL shapes these new patterns produce:
- `_has_aggregate_function()` detects `SUM(`, `AVG(`, etc. and promotes dimensions to measures
- `_tableau_refs_to_lookml()` converts bare column names to `${field}` references
- No renderer changes are needed

The classification layer (`classification/rules.py`) already classifies these formulas as `calculated_measure` or `calculated_dimension` — they just fail at translation time. No classification changes needed.

## Goals / Non-Goals

**Goals:**
- Add deterministic regex-based translation for all five pattern groups
- Maintain the existing pattern chain architecture (no structural changes)
- Strict TDD: tests first for every pattern
- Update SUPPORTED_CALCULATIONS.md

**Non-Goals:**
- No support for nested/composed patterns (e.g., `UPPER(LEFT([f], 3))`, `LEN(TRIM([f]))`)
- No changes to classification, renderer, baseline, or LLM paths
- No new dependencies
- No DATEPART part-name validation (unknown parts pass through as-is)

## Decisions

### Decision 1: Consolidated single-arg string function regex

**Choice:** Use one regex `^(UPPER|LOWER|TRIM|LEN)\s*\(\s*(\[[^\]]+\])\s*\)$` with a name-mapping dict, rather than four separate regexes.

**Alternatives considered:**
- *Four separate regexes* — more explicit, but ~60 lines of near-identical code
- *Generic `FUNC([field])` catch-all* — too broad, risks matching unwanted functions

**Rationale:** These four functions share identical shape (`FUNC([field])`). A mapping dict (`{"LEN": "LENGTH"}`, others identity) is clean and extensible. `REPLACE` has three args, so it gets its own regex.

### Decision 2: Insertion point — after row-level arithmetic, before LLM fallback

**Choice:** Insert all new patterns as a block between the existing row-level arithmetic handler and the LLM fallback section.

**Rationale:** Existing patterns are well-tested and order-sensitive (e.g., `_IF_ELSEIF_RE` must precede `_IF_THEN_ELSE_RE`). Adding new patterns at the end of the deterministic chain avoids shadowing existing matches. The internal order within the new block is:

```
1. ZN(AGG([field]))   ← must precede simple AGG and simple ZN
2. ZN([field])
3. ISNULL([field])
4. IFNULL([field], val)
5. Simple AGG([field])
6. String: UPPER/LOWER/TRIM/LEN
7. REPLACE([field], "old", "new")
8. TODAY() / NOW()
9. DATEPART('part', [field])
```

### Decision 3: `LEN` → `LENGTH`, `TODAY` → `CURRENT_DATE()`, `NOW` → `CURRENT_TIMESTAMP()`

**Choice:** Map to standard SQL function names rather than dialect-specific ones.

**Rationale:** LookML SQL runs against the configured database connection. Standard SQL names (`LENGTH`, `CURRENT_DATE()`, `CURRENT_TIMESTAMP()`, `EXTRACT`) work across BigQuery, Snowflake, Redshift, and Postgres — the most common Looker backends.

### Decision 4: `IFNULL` second arg — reuse `_translate_value()`

**Choice:** The replacement value in `IFNULL([field], replacement)` is processed via the existing `_translate_value()` helper, which handles field refs (`[Other]` → `other`), string literals (`"Unknown"` → `'Unknown'`), and numeric literals.

**Rationale:** Avoids duplicating value-translation logic. Consistent with how `IIF`, `CASE/WHEN`, and `IF/THEN/ELSE` already process their value arguments.

### Decision 5: `DATEPART` uses `EXTRACT(PART FROM col)` with a mapping dict

**Choice:** Map Tableau date-part strings to SQL `EXTRACT` keywords via:
```python
_DATEPART_MAP = {
    "year": "YEAR", "quarter": "QUARTER", "month": "MONTH",
    "day": "DAY", "week": "WEEK", "hour": "HOUR",
    "minute": "MINUTE", "second": "SECOND",
}
```

Unknown parts fall through to `needs_human_review` (not passed to EXTRACT).

**Rationale:** `EXTRACT` is ANSI SQL and supported by all major Looker backends. Tableau's `DATEPART` part names map cleanly to `EXTRACT` keywords.

## Risks / Trade-offs

- **Regex anchoring (`^...$`)** — All new patterns are anchored, meaning they only match standalone formulas. A formula like `UPPER([Name]) + " suffix"` won't match. This is intentional: composed expressions are left for the LLM. → Mitigation: Document this explicitly; it's consistent with existing patterns (e.g., `_LEFT_RE` is anchored too).

- **`ISNULL` produces boolean** — `ISNULL([f])` translates to `f IS NULL`, which is a boolean expression. The renderer always emits `type: number` for calculated fields. A `yesno` type would be more appropriate but requires renderer changes. → Mitigation: Accept `type: number` for now (0/1 is valid); flag as a future improvement.

- **No `COUNTD` in `_has_aggregate_function()`** — The renderer's `_has_aggregate_function()` regex may not detect `COUNT(DISTINCT ...)`. Need to verify. → Mitigation: Check and fix if needed (likely already handled since it matches `COUNT(`).
