## Context

The agent pipeline has 4 phases: ingest → analyze → generate → validate. The generate phase iterates over views from the semantic model and runs a ReAct loop per view to produce `.view.lkml` files. These are stored in `state["generated_artifacts"]` (a dict of path → content).

The deterministic writer path (`write_lookml_project`) already generates a model file via `_render_model()` which includes `connection:`, `include:` directives, and `explore:` blocks. This logic exists but is not used by the agent pipeline.

The validate phase checks `generated_artifacts` for syntax but only view files exist.

## Goals / Non-Goals

**Goals:**
- After all view files are generated, produce a `migrated.model.lkml` that includes `connection:`, `include:` for each view, and `explore:` blocks.
- Include the model file in `generated_artifacts` so the validate phase checks it.
- When the semantic model contains relationships, include `join:` blocks in explores.

**Non-Goals:**
- LLM-driven model generation for now — the model file is structurally deterministic (connection name, includes, explores). The LLM adds no value here.
- Multi-model support — one model file per run is sufficient.
- Custom explore labels from LLM — use the same `title()` logic from the existing `_render_model`.

## Decisions

### Decision 1: Deterministic model generation (no ReAct loop)

The model file is a structural artifact: it lists the connection, includes each view, and creates an explore per view. This is fully deterministic and doesn't benefit from LLM reasoning. We reuse the existing `_render_model` pattern from `writer.py` directly in the generate phase.

**Alternatives considered:**
- LLM-driven model generation via ReAct loop — adds latency and token cost for a predictable output. Can be added later if join inference needs LLM.
- Delegating to the existing `write_lookml_project` — couples the agent path to the deterministic writer, which has different input shapes.

### Decision 2: Connection name from workbook metadata

Use the workbook name or a normalized version as the `connection:` value. This matches the deterministic writer behavior. The user will need to update this to match their actual Looker connection name, but it's a reasonable default.

### Decision 3: Relationship-to-join mapping for explores

When `semantic_model["relationships"]` is non-empty, generate `join:` blocks inside the explore. Each relationship dict contains `from_view`, `to_view`, `type`, and `sql_on`. Map `type` to LookML `relationship:` (many_to_one, one_to_many, etc.).

If no relationships exist, generate simple explores without joins.

## Risks / Trade-offs

- **Connection name placeholder**: The generated `connection:` will be a placeholder from workbook metadata. Users must update it. → Document this in the migration report.
- **Join inference quality**: Relationships from the analyze phase may be incomplete. → Generates what's available; missing joins are better than no model file at all.
