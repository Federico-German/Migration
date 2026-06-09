## Why

Simple FIXED LOD expressions (`{FIXED [dim] : AGG([measure])}`) are the most common LOD pattern in Tableau workbooks, yet the current pipeline sends every one through the LLM ReAct loop — costing ~3-5s and ~$0.004 per field for work that is mechanically parseable. The formula structure is regular enough for a regex + template to produce the derived-table SQL, ViewSchema, and RelationshipSchema with 100% confidence, zero LLM tokens, and sub-millisecond latency. The LLM path remains the fallback for complex FIXED (multi-expression, embedded in larger formulas), INCLUDE, and EXCLUDE LODs.

## What Changes

- **New module `calculations/lod_translator.py`**: Regex-based parser for simple FIXED LODs. Extracts dimensions, aggregate function, and measure; emits derived-table SQL and structured parse result.
- **Baseline builder expansion**: `build_deterministic_baseline()` calls the new parser for fields classified as `lod_expression`. On match: creates a derived-table `ViewSchema`, a `RelationshipSchema` joining to the parent, and reclassifies the original field as a `dimension` referencing the new view — all with `confidence=1.0` and `needs_human_review=False`.
- **Schema update**: `RelationshipSchema.join_field` becomes `join_fields: List[str]` to support multi-dimension FIXED LODs with composite join keys. Single-dimension LODs emit a one-element list.
- **Classification refinement**: Simple FIXED LODs that match the regex get `confidence=1.0` in the baseline (upgraded from 0.0). Non-matching LODs retain `confidence=0.0` for LLM enrichment.
- **Translator update**: `translate_formula()` no longer hard-rejects all LODs — simple FIXED formulas that match the regex produce a `status="supported"` result with SQL.

## Non-goals

- INCLUDE and EXCLUDE LOD deterministic translation (remain LLM-only).
- Nested LOD handling (stays `unsupported`).
- Embedded LODs inside larger formulas (e.g., `SUM([Sales]) / {FIXED [Region] : SUM([Sales])}`) — these remain LLM-handled.
- Persistent Derived Table (PDT) configuration — the pre-pass emits native derived tables only.

## Capabilities

### New Capabilities

- `deterministic-fixed-lod`: Regex-based parsing and SQL generation for simple FIXED LOD expressions. Covers the `lod_translator.py` module, its integration into the baseline builder, and the schema change for composite join keys.

### Modified Capabilities

- `lod-translation`: The requirement "Deterministic path does not emit LOD LookML" is relaxed — simple FIXED LODs now produce deterministic derived-table views, relationships, and reclassified fields in the baseline. Complex and non-FIXED LODs still require LLM.
- `deterministic-baseline`: The baseline builder now returns multi-view output (parent + derived-table views) and non-empty relationships when simple FIXED LODs are present.
- `calculation-translation`: The hard-reject of all LOD formulas in `translate_formula()` is replaced with a conditional: simple FIXED → `status="supported"` with SQL; everything else → `needs_human_review` (unchanged).

## Impact

- **Code**: `calculations/lod_translator.py` (new), `agent/baseline.py`, `agent/schemas.py`, `calculations/translator.py`, `classification/rules.py` (confidence update)
- **Schema**: `RelationshipSchema.join_field → join_fields` — **BREAKING** for any code reading `join_field` as a string (generate phase, model renderer, tests)
- **Tests**: New unit tests for the parser + baseline integration; existing LOD tests updated for new confidence/schema
- **Dependencies**: None (pure Python regex, no new packages)
