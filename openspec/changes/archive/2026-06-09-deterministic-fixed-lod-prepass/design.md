## Context

LOD expressions are Tableau's most complex calculation type. The current pipeline classifies them as `lod_expression` (confidence=0.0), maps them to `lookml_type="derived_table"` with `needs_human_review=True`, and delegates all translation work to the LLM ReAct loop in the analyze phase. The LLM follows detailed prompt instructions to parse the formula, create a derived-table ViewSchema, add a RelationshipSchema, and reclassify the original field.

This works correctly but is expensive for the most common pattern: `{FIXED [dim] : AGG([measure])}`. These formulas are structurally regular — a regex can reliably extract dimensions, aggregate function, and measure — and the SQL template is predictable (`SELECT dims, AGG(measure) FROM parent GROUP BY dims`).

v1 (`bi_nomad`) solved this with `backend/src/translation/lod_translator.py` using `_FIXED_LOD_RE`. We port the concept (not the code) to v2's architecture.

## Goals / Non-Goals

**Goals:**
- Deterministically translate simple FIXED LODs (full-formula, single aggregation, no nesting) into derived-table views + relationships + reclassified fields
- Produce these in the baseline builder (before the ReAct loop) so the LLM never sees them
- Achieve confidence=1.0 and needs_human_review=False for matched fields
- Zero LLM tokens, sub-millisecond latency per matched field

**Non-Goals:**
- Handling INCLUDE or EXCLUDE LODs deterministically
- Handling FIXED LODs embedded in larger formulas (e.g., `SUM([Sales]) / {FIXED ...}`)
- Nested LOD handling (already classified as `unsupported`)
- PDT (Persistent Derived Table) scheduling or configuration
- Changing `RelationshipSchema` from `join_field: str` to `List[str]` — multi-dimension uses comma-separated strings (existing pattern)

## Decisions

### Decision 1: New module `calculations/lod_translator.py`

**Choice:** Standalone module with `parse_simple_fixed_lod(formula) → LodParseResult | None` and `generate_lod_sql(parse_result, parent_view) → str`.

**Alternatives considered:**
- (A) Inline in `baseline.py` — rejected: not independently testable, grows an already-large file
- (B) Extend `translator.py` — rejected: `translate_formula()` returns `TranslationResult` which doesn't carry ViewSchema/relationship info. LOD translation is fundamentally different (creates new views, not just SQL).

**Rationale:** The LOD translator has a distinct responsibility (parse formula → structured multi-view output). A standalone module keeps it testable in isolation and follows the existing `calculations/` package pattern.

### Decision 2: Regex scope — full-formula only

**Choice:** The regex matches `^{ FIXED <dims> : AGG(<measure>) }$` (anchored). Embedded LODs (LOD inside a larger expression) are not matched.

```python
_SIMPLE_FIXED_LOD_RE = re.compile(
    r"^\{\s*FIXED\s+"
    r"((?:\[[^\]]+\]\s*(?:,\s*)?)+)"   # one or more [Dimension] separated by commas
    r"\s*:\s*"
    r"(SUM|AVG|MIN|MAX|COUNT|COUNTD)"   # aggregate function
    r"\s*\(\s*"
    r"(\[[^\]]+\])"                      # single [Measure]
    r"\s*\)\s*\}$",
    re.IGNORECASE,
)
```

**Rationale:** Anchoring ensures only "pure" FIXED LOD formulas are matched. Embedded LODs have complex semantics (the outer expression context matters) that require LLM reasoning.

### Decision 3: Integration point — `build_deterministic_baseline()`

**Choice:** After `classify_field()` returns `lod_expression`, the baseline builder calls `parse_simple_fixed_lod()`. On match, it:
1. Creates a derived-table view dict
2. Adds a relationship dict
3. Reclassifies the original field as dimension

**Data flow:**

```
┌──────────────────────────────────────────────────────────────────────┐
│ build_deterministic_baseline(ds)                                     │
│                                                                      │
│   field_schemas = []                                                 │
│   derived_views = []                                                 │
│   relationships = []                                                 │
│                                                                      │
│   for nf in ds.fields:                                               │
│     cr = classify_field(nf)                                          │
│     if cr.category == "lod_expression":                              │
│       parsed = parse_simple_fixed_lod(nf.formula)                    │
│       if parsed:                                                     │
│         ┌─────────────────────────────────────────────────────┐      │
│         │ • generate derived-table view name                   │      │
│         │ • generate SQL via generate_lod_sql(parsed, parent)  │      │
│         │ • create ViewSchema dict (sql_table_name=None)       │      │
│         │ • create RelationshipSchema dict                     │      │
│         │ • reclassify field: lookml_type="dimension",         │      │
│         │   sql="${derived_view.agg_alias}", confidence=1.0    │      │
│         └─────────────────────────────────────────────────────┘      │
│       else:                                                          │
│         # Leave as derived_table / needs_human_review (LLM path)     │
│     else:                                                            │
│       # Existing logic (translate_formula, etc.)                     │
│                                                                      │
│   return {                                                           │
│     "views": [parent_view, *derived_views],                          │
│     "relationships": relationships,                                  │
│     "warnings": [...]                                                │
│   }                                                                  │
└──────────────────────────────────────────────────────────────────────┘
```

**Rationale:** The baseline builder is the existing integration point for all deterministic work before the LLM. Adding LOD expansion here means the ReAct loop never sees simple FIXED LODs — they arrive pre-translated with confidence=1.0.

### Decision 4: Keep `join_field: str` — no schema change

**Choice:** Multi-dimension FIXED LODs emit `join_field="dim1, dim2"` (comma-separated string).

**Alternatives considered:**
- (A) Change `join_field` to `join_fields: List[str]` — rejected: breaking change, `_normalize_relationship()` already coerces lists to comma-separated strings, and `render_model_content()` doesn't consume `join_field` directly (it uses `sql_on`).

**Rationale:** The existing pattern already handles multi-value join fields as comma-separated strings. The generate-phase LLM produces `sql_on` expressions directly. No schema migration needed.

### Decision 5: `translate_formula()` becomes conditional for LODs

**Choice:** Replace the blanket LOD hard-reject in `translate_formula()` with:
1. Try `parse_simple_fixed_lod()` first
2. If match → return `TranslationResult(status="supported", sql_candidate=<derived_sql>)`
3. If no match → existing `needs_human_review` return (unchanged)

**Rationale:** Keeps `translate_formula()` as the single entry point for formula translation. The baseline builder already calls it; it just needs to stop hard-rejecting simple FIXED LODs.

### Decision 6: Derived-table view field structure

Each derived-table view contains:
- One `dimension` per FIXED dimension, with `primary_key=True` on the first (or only) dimension
- One `dimension` for the aggregate result (the value column)
- `sql_table_name=None` (signals derived table to the generate phase)
- `source_datasource` matching the parent view's source

The aggregate alias follows:
- SUM → `total_<measure>` 
- AVG → `avg_<measure>`
- MIN → `min_<measure>`
- MAX → `max_<measure>`
- COUNT → `count_<measure>`
- COUNTD → `unique_<measure>`

### Decision 7: LLM still enriches non-matching LODs

The ReAct loop continues to handle:
- Embedded FIXED LODs (in larger expressions)
- INCLUDE / EXCLUDE LODs
- Multi-aggregation or complex FIXED formulas

These arrive in the baseline with `lookml_type="derived_table"`, `needs_human_review=True`, `confidence=0.0` — the existing behavior. The LLM prompt instructions remain unchanged.

## Risks / Trade-offs

**Regex false negatives** → Fields that are structurally simple but have unusual whitespace or formatting might not match. Mitigation: The regex is intentionally permissive on whitespace. Non-matching formulas gracefully fall through to the LLM path (no incorrect output, just no optimization).

**Regex false positives** → Extremely unlikely given the anchored pattern and strict syntax. Mitigation: Generated SQL is deterministic and predictable; the `_fix_derived_table_source()` post-processor in the generate phase already validates FROM references.

**Naming collisions** → Two FIXED LODs with same dimensions/measure but different parent views could conflict. Mitigation: View name includes parent view prefix (`{parent}_{dim}_{agg}_{measure}`).

**Test churn** → Existing tests assert LODs always get `needs_human_review=True` and `sql_candidate=None`. These need updating. Mitigation: Tests are well-structured with parametrize; changes are localized.

**`render_model_content` integration** → The model renderer expects `from_view`/`to_view`/`sql_on` but `RelationshipSchema` stores `left_view`/`right_view`/`join_field`. This is a pre-existing disconnect. The generate-phase LLM already bridges this gap when it writes the model file. For deterministic-only mode, a small transformation is needed. Mitigation: Add a helper `_relationship_to_model_join()` if deterministic model rendering is required.
