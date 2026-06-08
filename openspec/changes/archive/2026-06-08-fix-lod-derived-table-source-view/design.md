## Context

The `llm-lod-support` change introduced LOD expression handling: the analyze phase creates derived-table `ViewSchema` entries (with `sql_table_name: null`) and `RelationshipSchema` entries joining them to the parent view. The generate phase then asks the LLM to write LookML for each view, including `derived_table: { sql: SELECT ... FROM ${<parent_view>.SQL_TABLE_NAME} ... }` blocks.

The bug: the generate phase passes only the individual view dict to the LLM (line 644-651 of `phases.py`). The LLM must guess the parent view name from `source_datasource` (a raw label). This is non-deterministic — the LLM sometimes produces `${order.SQL_TABLE_NAME}` or `${superstore.SQL_TABLE_NAME}` instead of the correct name.

### Constraints
- TDD is mandatory: RED → GREEN → REFACTOR for every behavior.
- Follow existing post-processing pattern (`_inject_hierarchy_lookml`) — deterministic fixup after LLM writes.
- No schema changes — use existing `RelationshipSchema` and `ViewSchema` fields.
- No new dependencies.

## Goals / Non-Goals

**Goals:**
- Deterministically resolve the correct parent view name for each derived table view.
- Patch the `FROM ${...}.SQL_TABLE_NAME}` reference after LLM generation.
- Include the parent view name in the LLM user message to reduce fixups needed.
- Regression test proving the wrong source view gets corrected.

**Non-Goals:**
- Changing analyze phase prompts or behavior.
- Adding new schema fields.
- Handling derived tables from non-LOD sources.

## Decisions

### Decision 1: Resolve parent view via relationships, fallback to source_datasource match

`_resolve_parent_view_name(view_name, views, relationships)`:

1. **Primary**: scan `relationships` for an entry where `right_view == view_name`. Return `left_view`.
2. **Fallback**: find the first non-derived-table view (i.e., `sql_table_name is not None`) whose `source_datasource` matches the target view's `source_datasource`. Return its `name`.
3. **None**: if neither matches, return `None` (no fixup attempted).

The relationship path is authoritative because the analyze LLM explicitly creates `RelationshipSchema(left_view=parent, right_view=derived)`. The fallback handles cases where the LLM omitted the relationship.

**Alternatives considered:**
- *Normalize `source_datasource` directly*: Fragile — `normalize_identifier("Edge Case Superstore")` might not produce the same result as the view name if the view was renamed by the LLM.
- *Store parent_view_name on ViewSchema*: Requires a schema change and backfill logic. Unnecessary when the relationship already carries this data.

### Decision 2: Regex-based deterministic patching of FROM clause

`_fix_derived_table_source(content, parent_view_name)`:

Uses `re.sub(r'\$\{[^}]+\.SQL_TABLE_NAME\}', ...)` to replace all `${<anything>.SQL_TABLE_NAME}` references with `${<correct_parent>.SQL_TABLE_NAME}`.

This is safe because:
- Derived table views have exactly one `FROM ${...}.SQL_TABLE_NAME}` reference.
- The only `SQL_TABLE_NAME` references in a derived table are source-table references — no other use of this pattern exists in LookML.

**Alternatives considered:**
- *LookML parser/AST manipulation*: Overkill — a regex on `SQL_TABLE_NAME` is sufficient and deterministic.
- *Only enhance the prompt*: Does not guarantee correctness — the LLM can still hallucinate.

### Decision 3: Enhance user message with parent view name

Before the ReAct loop, if the view is a derived table and the parent view name is resolved, append to the user message:

```
IMPORTANT: This is a derived table view. The parent view name is '<name>'.
Use FROM ${<name>.SQL_TABLE_NAME} in the derived_table SQL block.
```

This reduces the number of LLM mistakes (fewer post-processing fixups), but the deterministic patching is the safety net.

## Data Flow

```
run_generate_phase
  │
  ├── for each view in semantic_model["views"]:
  │     │
  │     ├── is derived table? (sql_table_name is None, not all-params)
  │     │     │
  │     │     yes ──► _resolve_parent_view_name(view_name, views, relationships)
  │     │     │         │
  │     │     │         ├── relationship match → parent_view_name
  │     │     │         └── source_datasource fallback → parent_view_name
  │     │     │
  │     │     ├── Append parent view hint to user_msg
  │     │     │
  │     │     ├── Run ReAct loop (LLM writes LookML)
  │     │     │
  │     │     └── _fix_derived_table_source(content, parent_view_name)
  │     │           │
  │     │           └── Patch ${wrong.SQL_TABLE_NAME} → ${parent.SQL_TABLE_NAME}
  │     │               Write patched content to disk
  │     │
  │     └── not derived table → existing flow (unchanged)
  │
  └── render model file (unchanged)
```

## Risks / Trade-offs

- **Regex is too broad**: `${<anything>.SQL_TABLE_NAME}` could in theory match something other than the FROM clause. In practice, the only `SQL_TABLE_NAME` references in a derived table view are source-table references. Low risk.
- **Multiple source tables**: A derived table joining two different source tables would have both references overwritten to the same parent. This does not occur with LOD-derived tables (single source), and the `needs_human_review` flag catches edge cases.
- **Fallback resolution picks wrong parent**: If multiple non-derived views share the same `source_datasource`, the fallback picks the first match. The relationship path avoids this — the fallback is a last resort.
