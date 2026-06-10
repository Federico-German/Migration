## Context

Tableau datasources can be backed by custom SQL queries instead of direct table references. In the Tableau XML, these appear as `<relation type="text">SELECT ...</relation>` under the `<connection>` element. The current extractor detects this pattern and emits a warning, but discards the SQL text — resulting in a view with a bogus `sql_table_name` (the datasource's name) instead of a correct LookML `derived_table` block.

Current data flow:

```
<relation type="text">SQL HERE</relation>
        ↓
_extract_relation_metadata() → warns, returns (None, None)
        ↓
DatasourceInventory(table_name=None)
        ↓
NormalizedDatasource(table_name=None)
        ↓
render_view() → sql_table_name: <ds_name> ;;  ← WRONG
```

## Goals / Non-Goals

**Goals:**
- Extract custom SQL text and carry it through to LookML output as a `derived_table` block.
- Retain the existing warning for human review (dialect adjustments may be needed).
- Maintain full backward compatibility — no existing behavior changes for table-based datasources.

**Non-Goals:**
- SQL dialect translation or transformation.
- Parsing the custom SQL to extract column/table metadata.
- Handling custom SQL within joined datasources (the join tree handles those separately).

## Decisions

### Decision 1: Add `custom_sql` field to both inventory and semantic models

**Choice:** Add `custom_sql: Optional[str] = None` to `DatasourceInventory` and `NormalizedDatasource`.

**Alternative considered:** Return a 3-tuple `(schema, table_name, custom_sql)` from `_extract_relation_metadata()`. Rejected because it breaks the existing call site interface for a single new field, and the caller already constructs `DatasourceInventory` directly — adding a model field is cleaner.

**Alternative considered:** Reuse `table_name` to store the SQL text with a sentinel prefix (e.g., `__SQL__:SELECT ...`). Rejected — stringly-typed hacks; a dedicated field is clearer.

### Decision 2: Extract SQL from `text_relations[0].text` in the extractor

**Choice:** In `_extract_relation_metadata`, when `text_relations` exist and `table_relations` is empty, extract `text_relations[0].text.strip()` and store it on `DatasourceInventory.custom_sql`. The caller at line ~80 in `_extract_datasources` passes it through to the model constructor.

Implementation approach: Rather than changing `_extract_relation_metadata`'s return signature, the extraction is done in the caller (`_extract_datasources`) after the call, since the caller already has access to `conn_el`.

### Decision 3: Renderer branches on `custom_sql` presence

**Choice:** In `render_view()`, check `ds.custom_sql` before emitting the `sql_table_name` line. If present, emit:
```lookml
  derived_table: {
    sql: <custom_sql> ;;
  }
```

This mirrors how the LLM agent's generate phase already handles LOD-derived `derived_table` views — same LookML pattern, different source.

### Decision 4: Mixed text+table relations → table wins, no custom_sql

**Choice:** When a datasource has both `<relation type="text">` and `<relation type="table">`, the table relation is used for `db_schema`/`table_name` and `custom_sql` remains `None`. The table relation is the "real" source; the text relation may be auxiliary.

## Data Flow (After Change)

```
<relation type="text">SQL HERE</relation>
        ↓
_extract_datasources() → extracts .text from <relation type="text">
        ↓
DatasourceInventory(table_name=None, custom_sql="SQL HERE")
        ↓
_normalize_datasources() → passes custom_sql through
        ↓
NormalizedDatasource(table_name=None, custom_sql="SQL HERE")
        ↓
render_view() → derived_table: { sql: SQL HERE ;; }  ← CORRECT
```

## Risks / Trade-offs

- **SQL dialect mismatch** → Mitigation: The existing warning is retained, flagging these views for human review. The LLM agent can refine the SQL in the generate phase if needed.
- **Multi-statement custom SQL** → Mitigation: Rare in practice. LookML `derived_table` supports any valid SQL; we emit as-is.
- **Whitespace/formatting** → Mitigation: `.strip()` on extraction. The SQL text is otherwise preserved verbatim — no reformatting.
