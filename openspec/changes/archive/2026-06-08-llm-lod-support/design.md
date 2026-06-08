## Context

Tableau LOD (Level of Detail) expressions compute aggregations at a granularity different from the current view. There are three variants: FIXED (absolute grain), INCLUDE (finer grain), and EXCLUDE (coarser grain). The pipeline currently hard-rejects all LOD expressions at classification as `unsupported`, which means they never reach the LLM agent and produce only a `# TODO` comment in the output.

The LookML equivalent of a FIXED LOD is a derived table view joined to the parent explore. The knowledge base at `knowledge/tableau/functions/lod_expressions.md` and `knowledge/lookml/syntax/derived_tables.md` already documents these patterns in detail. The LLM agent has tools to create views and write LookML — it just needs the fields to reach it.

### Constraints
- TDD is mandatory: RED → GREEN → REFACTOR for every behavior.
- The deterministic path (no LLM) must remain safe — LOD fields become `needs_human_review`, never silently emitted.
- No new Pydantic schema fields — the LLM creates new `ViewSchema` and `RelationshipSchema` entries using existing structures.
- No new external dependencies.

## Goals / Non-Goals

**Goals:**
- Reclassify LOD expressions so they flow through to the LLM agent instead of being killed at classification.
- Let the LLM analyze phase parse LOD formulas, create derived table views, and add explore joins.
- Let the LLM generate phase emit `derived_table:` blocks and join definitions.
- Keep nested LODs as `unsupported`.
- Keep the deterministic path safe — LOD fields are `needs_human_review` without LLM.

**Non-Goals:**
- Deterministic (rule-based) LOD translation — no regex-to-SQL for LODs.
- PDT materialization configuration.
- Nested LOD support.
- Changes to the deterministic renderer.

## Decisions

### Decision 1: New classification category `lod_expression`

LOD formulas (`{FIXED ...}`, `{INCLUDE ...}`, `{EXCLUDE ...}`) get a new category `lod_expression` instead of `unsupported`. Nested LODs (detected by two `{FIXED` patterns) stay `unsupported`.

The new category carries `confidence=0.0` and `human_review_recommended=True`, ensuring the field is always flagged but not killed.

**Alternatives considered:**
- *Keep as `unsupported` but add an LLM escape hatch*: Requires the LLM to override an `unsupported` classification, which violates the principle that `unsupported` is a terminal state.
- *Use `needs_human_review` directly*: Loses the LOD-specific signal that tells the analyze prompt what kind of enrichment to perform.

### Decision 2: Baseline maps `lod_expression` → `lookml_type="derived_table"`

The `CATEGORY_TO_LOOKML_MAP` in `agent/baseline.py` gets a new entry:

```python
"lod_expression": {
    "lookml_type": "derived_table",
    "needs_human_review": True,
}
```

The `LookMLType` literal in `agent/schemas.py` already includes `"derived_table"` — it was added during the LangGraph migration but never used. Now it gets activated.

**Alternatives considered:**
- *Map to `"dimension"` with a flag*: Loses the derived-table semantic that the generate phase needs.
- *New LookMLType value*: Unnecessary — `"derived_table"` already exists.

### Decision 3: LLM creates new views + relationships (Option B)

When the analyze phase encounters a field with `lookml_type="derived_table"`, the LLM:

1. Parses the LOD formula to identify type (FIXED/INCLUDE/EXCLUDE), dimensions, aggregate, and measure.
2. Creates a **new `ViewSchema`** for the derived table (e.g., `orders_customer_total_sales`) with dimension fields for the FIXED dimensions and a dimension/measure for the aggregated value.
3. Adds a **`RelationshipSchema`** joining the new view to the parent view on the shared dimension.
4. Reclassifies the original field to `lookml_type="dimension"` with `sql` referencing the new derived table view's field.

This uses entirely existing schema structures — no new fields on `FieldSchema` or `ViewSchema`.

**Alternatives considered:**
- *Option A: LOD metadata fields on FieldSchema*: Adds `lod_type`, `lod_dimensions`, `lod_aggregate`, `lod_measure` fields to FieldSchema. The generate phase would then need to interpret these and create the derived table. More coupling, new schema fields, and puts structural logic in the generate phase instead of the analyze phase.

### Decision 4: Deterministic translator unchanged

The `translate_formula()` function in `calculations/translator.py` continues to hard-reject LOD with `status="needs_human_review"`. The LLM agent path does not use `translate_formula()` for LOD fields — it generates LookML directly in the generate phase's ReAct loop. This keeps the deterministic translator conservative and safe.

**Alternatives considered:**
- *Return structured LOD metadata from translator*: Would require new return types and the baseline to interpret them. Unnecessary since the LLM handles the full translation.

### Decision 5: LOD inside larger formulas handled by LLM

Formulas like `SUM([Sales]) / {FIXED [Region] : SUM([Sales])}` contain an LOD expression embedded in a larger calculation. The classification layer detects the LOD pattern and classifies the entire field as `lod_expression`. The LLM then handles the full formula — creating a derived table for the LOD part and wiring the outer calculation to reference it.

### Decision 6: Prompt extensions for LOD

The analyze prompt gets a new `## LOD Expression Handling` section instructing the LLM to:
- Identify LOD type, dimensions, aggregate, and measure from the formula
- Create a new derived table view with appropriate dimensions and measures
- Add a relationship for the explore join
- Reclassify the original field

The generate prompt gets a new `## Derived Table Views` section instructing the LLM to:
- Emit `derived_table: { sql: ... ;; }` for views with no `sql_table_name`
- Set `primary_key: yes` on the join-key dimension
- Use the knowledge base patterns for reference

## Data Flow

```
┌────────────────────────────────────────────────────────────────────┐
│  Classification                                                    │
│                                                                    │
│  Formula: "{FIXED [Customer ID] : SUM([Sales])}"                   │
│       │                                                            │
│       ▼                                                            │
│  _is_lod() = true, _is_nested_lod() = false                       │
│       │                                                            │
│       ▼                                                            │
│  category = "lod_expression", confidence = 0.0                     │
└────────────────────────────────────────────────────────────────────┘
       │
       ▼
┌────────────────────────────────────────────────────────────────────┐
│  Baseline                                                          │
│                                                                    │
│  CATEGORY_TO_LOOKML_MAP["lod_expression"]                          │
│       │                                                            │
│       ▼                                                            │
│  lookml_type = "derived_table", needs_human_review = True          │
└────────────────────────────────────────────────────────────────────┘
       │
       ▼
┌────────────────────────────────────────────────────────────────────┐
│  Analyze Phase (LLM)                                               │
│                                                                    │
│  Input: field with lookml_type="derived_table",                    │
│         formula="{FIXED [Customer ID] : SUM([Sales])}"             │
│                                                                    │
│  LLM actions:                                                      │
│  1. Parse → type=FIXED, dims=[customer_id], agg=SUM, measure=sales │
│  2. Create new ViewSchema:                                         │
│     name: "orders_customer_total_sales"                            │
│     sql_table_name: null                                           │
│     fields: [customer_id (PK dim), total_sales (dim)]              │
│  3. Add RelationshipSchema:                                        │
│     left=orders, right=orders_customer_total_sales                 │
│     join_field=customer_id, rel=many_to_one                        │
│  4. Reclassify original field:                                     │
│     lookml_type → "dimension"                                      │
│     sql → "${orders_customer_total_sales.total_sales}"             │
└────────────────────────────────────────────────────────────────────┘
       │
       ▼
┌────────────────────────────────────────────────────────────────────┐
│  Generate Phase (LLM)                                              │
│                                                                    │
│  For regular views → normal .view.lkml                             │
│  For derived table views (sql_table_name=null) → view with         │
│    derived_table: { sql: SELECT ... GROUP BY ... ;; }              │
│  Model file → explore with join: block from RelationshipSchema     │
└────────────────────────────────────────────────────────────────────┘
```

## Risks / Trade-offs

- **LLM generates incorrect derived table SQL**: The validate phase catches syntax errors, and `needs_human_review` stays true until the LLM explicitly clears it with high confidence. The knowledge base provides well-documented patterns to guide the LLM.
- **LLM doesn't understand the source table name**: The parent view's `sql_table_name` is available in the semantic model; the analyze prompt instructs the LLM to use it.
- **INCLUDE/EXCLUDE LODs are view-dependent**: The LLM may not always get the right grain. Mitigation: INCLUDE/EXCLUDE fields keep `needs_human_review=True` even after LLM enrichment, and the reasoning record documents the LLM's interpretation.
- **Join cardinality guessed wrong**: Default to `many_to_one` for FIXED LODs (the most common case). The validate phase can flag suspicious cardinalities.
- **Multiple LOD fields generating duplicate derived table views**: The LLM should deduplicate by reusing a derived table view when two LOD fields share the same FIXED dimensions and source table. The prompt instructs this but it's best-effort.
