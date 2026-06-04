## Context

The deterministic baseline builder (`agent/baseline.py`) and formula translator (`calculations/translator.py`) form the foundation of every migration run. Even when the LLM path is active, the baseline is the starting point the LLM enriches. Four quality gaps were identified in evaluation (P2 items 7–10):

1. Calculated fields with internal Tableau names like `[Calculation_1151795661855404035]` keep those names in LookML, despite Tableau storing a human-readable `caption` attribute.
2. All measures get `type: sum` — the Tableau XML `aggregation` attribute and field-name patterns are ignored.
3. `primary_key: yes` is never set — every view lacks a PK, which hurts Looker symmetric aggregate performance.
4. Only 4 formula patterns translate deterministically; common functions (IIF, CASE/WHEN, date functions) fall through.

The LLM analyze phase already has prompts to fix issues 1–3, but relying on LLM for basic deterministic improvements wastes tokens and fails in offline mode.

## Goals / Non-Goals

**Goals:**
- Improve deterministic baseline quality so the LLM has less to fix (fewer tokens, faster runs).
- Produce usable LookML output even in fully deterministic mode (no LLM).
- Maintain backward compatibility — no existing test should break.
- Strict TDD: every new behavior gets failing tests first.

**Non-Goals:**
- Full Tableau formula coverage (LOD, table calcs remain unsupported by design).
- Embedding-based knowledge search (stays keyword-only).
- Changes to the LLM prompts or ReAct loop behavior.
- Changes to the LangGraph state schema or phase orchestration.

## Decisions

### Decision 1: Caption-first naming for calculated fields

**Choice:** In `normalize.py`, use `calculated_field.caption or calculated_field.name` as the input to `normalize_identifier()` and as the label.

**Alternatives considered:**
- *LLM-only renaming* — already exists in the analyze prompt but wastes a round-trip for something the XML already tells us.
- *Separate renaming pass* — unnecessary complexity; the normalizer already processes every field.

**Rationale:** The caption is the name the Tableau author chose. It's available in the XML at extraction time and costs zero compute.

### Decision 2: Extract `aggregation` attribute into inventory models

**Choice:** Add `aggregation: Optional[str] = None` to both `FieldRef` and `CalculatedFieldInventory`. Populate from `<column aggregation="...">` in `extractor.py`.

**Alternatives considered:**
- *Parse aggregation from formula text* — unreliable; `SUM([Sales])` doesn't distinguish a `sum` measure from a dimension with a SUM formula.
- *Only use name heuristics* — misses the ground truth Tableau provides.

**Rationale:** Tableau stores the author's intended aggregation. This is the most reliable signal.

### Decision 3: Three-tier measure-type inference

```
┌────────────────────────────────────────┐
│ 1. aggregation attr (from Tableau XML) │  ← highest priority
│    "Sum" → sum, "Count" → count, etc.  │
├────────────────────────────────────────┤
│ 2. Field name heuristics               │  ← fallback
│    *_count → count, avg_* → average    │
│    *_min → min, *_max → max            │
├────────────────────────────────────────┤
│ 3. Datatype fallback (current logic)   │  ← last resort
│    integer/real → sum                   │
│    string → count_distinct              │
└────────────────────────────────────────┘
```

**Choice:** Cascade through all three tiers. First non-None wins.

**Rationale:** Each tier adds signal; combined they cover the vast majority of real-world measures correctly.

### Decision 4: Primary key heuristic — one per view, best-match wins

**Choice:** After building all `FieldSchema` dicts for a view, scan for the best PK candidate:

1. Filter: `lookml_type == "dimension"` and `datatype in ("integer", "string")`
2. Score by name pattern: exact `"id"` (score 3), `*_id` (score 2), `*_key`/`pk`/`record_id`/`unique_id` (score 1)
3. Highest score wins. Ties broken by shortest name (more specific). No match → no PK set.

**Alternatives considered:**
- *Mark all `*_id` fields* — Looker only allows one PK per view, so multi-mark is wrong.
- *LLM-only* — already partially happens in analyze, but offline mode gets nothing.
- *Database metadata* — not available in offline `.twb` parsing.

**Rationale:** Simple, deterministic, correct for the common case. The LLM can override if the heuristic picks wrong.

### Decision 5: Expanded formula patterns — additive regex rules

**Choice:** Add these patterns to `translator.py` in priority order after existing patterns:

| Pattern | Regex target | SQL output |
|---------|-------------|------------|
| IIF(cond, t, f) | `_IIF_RE` | `CASE WHEN cond THEN t ELSE f END` |
| IIF(cond, t, f, n) | `_IIF_RE` | `CASE WHEN cond IS NULL THEN n WHEN cond THEN t ELSE f END` |
| CASE [f] WHEN v1 THEN r1 ... END | `_CASE_WHEN_RE` | `CASE field WHEN v1 THEN r1 ... END` |
| DATEADD(part, n, date) | `_DATEADD_RE` | `DATEADD(part, n, field)` |
| DATEDIFF(part, d1, d2) | `_DATEDIFF_RE` | `DATEDIFF(part, field1, field2)` |
| CONTAINS(str, sub) | `_CONTAINS_RE` | `field LIKE '%sub%'` |
| LEFT(str, n) / RIGHT(str, n) | `_LEFT_RIGHT_RE` | `LEFT(field, n)` / `RIGHT(field, n)` |
| ROUND(expr, n) | `_ROUND_RE` | `ROUND(expr, n)` |

**Alternatives considered:**
- *AST-based parser* — correct for deeply nested formulas but massive effort; overkill for the ~80% of formulas these regexes cover.
- *LLM-only* — already the fallback; adding deterministic patterns reduces LLM dependency.

**Rationale:** Regexes are fast, testable, and transparent. They handle the flat (non-nested) cases that make up the bulk of real-world Tableau formulas. Complex/nested cases still fall through to the LLM or human review — which is the correct behavior.

### Decision 6: Propagate `aggregation` through normalization

**Choice:** `NormalizedField` gains `aggregation: Optional[str] = None`. The normalizer copies it from `FieldRef.aggregation` / `CalculatedFieldInventory.aggregation`. The baseline builder passes it to `_infer_measure_type`.

**Rationale:** The signal must flow from extractor → normalizer → baseline without loss.

## Risks / Trade-offs

- **PK heuristic picks wrong field** → Mitigation: LLM analyze phase can override; validate phase already checks for PK presence. False positive is low-risk (Looker won't break, just suboptimal).
- **Caption may collide with another field's name** → Mitigation: `resolve_collisions()` already handles duplicates with `_2`, `_3` suffixes. No new logic needed.
- **New regex patterns may have edge cases** → Mitigation: TDD with explicit edge-case scenarios (empty strings, nested brackets, unusual whitespace). LLM fallback remains the safety net.
- **`aggregation` attribute missing in some Tableau versions** → Mitigation: Field is `Optional[str]`; `None` falls through to existing datatype-based inference. No regression.
