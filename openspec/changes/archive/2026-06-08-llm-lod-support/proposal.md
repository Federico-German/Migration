## Why

LOD (Level of Detail) expressions are one of Tableau's most-used advanced features. Currently the pipeline hard-rejects all three LOD variants (FIXED, INCLUDE, EXCLUDE) — classifying them as `unsupported`, skipping them in translation, and emitting only a `# TODO` comment in the generated LookML. Real-world Tableau workbooks frequently contain FIXED LOD fields for customer lifetime value, cohort analysis, and proportion-of-total calculations. Blocking them means a significant chunk of business logic is silently dropped during migration.

The knowledge base already documents clear LookML equivalents for LOD expressions: derived table views joined to the parent explore. The LLM agent path has the context and tooling to generate these, but is currently blocked by the deterministic layer's hard-reject.

## What Changes

- **Reclassify LOD expressions** from `unsupported` to a new `lod_expression` category so LOD fields stay alive in the pipeline instead of being killed at classification.
- **Map LOD fields to `lookml_type="derived_table"`** in the baseline builder so the analyze phase receives them with the right signal.
- **Instruct the analyze prompt** to parse LOD formulas, infer the grain (FIXED dimensions, aggregate, measure), and produce a new derived-table `ViewSchema` + `RelationshipSchema` in the semantic model — no new Pydantic schema fields needed.
- **Instruct the generate prompt** to emit `derived_table:` blocks for views with no `sql_table_name`, and render the join in the model file.
- **Update the documentation** (`SUPPORTED_CALCULATIONS.md`, knowledge base) to reflect that FIXED LOD is now LLM-supported and INCLUDE/EXCLUDE are best-effort.

## Non-goals

- **Nested LOD expressions** (`{FIXED [A] : AVG({FIXED [B] : SUM([C])})}`) — remain `unsupported` for v1.
- **Deterministic LOD translation** — the deterministic path (`--mode deterministic`, no LLM) does not attempt LOD translation; fields remain `needs_human_review`.
- **Table calculations** — remain unsupported; this change does not affect table calc handling.
- **Persistent Derived Tables (PDTs)** — the generated derived tables are ephemeral; PDT materialization config is out of scope.
- **Cross-view LOD references** — an LOD referencing fields from a different datasource is flagged for human review.

## Capabilities

### New Capabilities
- `lod-translation`: Detect LOD expressions, classify them as `lod_expression`, and let the LLM generate derived table views with explore joins in the agent path.

### Modified Capabilities
- `field-classification`: Add `lod_expression` category; stop hard-rejecting LOD as `unsupported`.
- `deterministic-baseline`: Map `lod_expression` → `lookml_type="derived_table"` with `needs_human_review=True`.
- `llm-lookml-generation`: Analyze prompt handles LOD fields; generate prompt emits derived table views.

## Impact

- **Classification** (`classification/rules.py`): `_is_lod()` → new category `lod_expression` instead of `unsupported`. Nested LODs stay `unsupported`.
- **Baseline** (`agent/baseline.py`): New `CATEGORY_TO_LOOKML_MAP` entry for `lod_expression`.
- **Prompts** (`agent/prompts.py`): Analyze and generate system prompts extended with LOD-specific instructions.
- **Translation** (`calculations/translator.py`): No changes — the LLM path bypasses the deterministic translator for LOD fields.
- **Renderer** (`lookml/renderer.py`): No changes — the LLM generate phase writes LookML directly.
- **Docs** (`docs/SUPPORTED_CALCULATIONS.md`): LOD section updated to reflect LLM-assisted support.
- **Knowledge base**: Already has comprehensive LOD→LookML patterns; no changes needed.
- **No new dependencies.**
