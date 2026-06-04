## Context

Tableau workbooks store table information in a nested XML structure:

```xml
<datasource name='federated.abc123' caption='Orders'>
  <connection class='snowflake' dbname='ANALYTICS' server='acme.snowflake'>
    <relation name='ORDERS' table='[PUBLIC].[ORDERS]' type='table' />
  </connection>
</datasource>
```

The `<relation>` element carries:
- `table` attribute: The fully qualified `[schema].[table]` reference (with brackets)
- `name` attribute: The bare table name
- `type` attribute: `table`, `join`, `text`, etc.

Currently `_extract_datasources` in `inventory/extractor.py` reads `connection.class`, `connection.dbname`, and `connection.server` but stops there — it never descends into `<relation>`.

The renderer in `lookml/renderer.py` then does `table_name = ds.dbname or ds.name`, which yields a database name or internal ID, not a table reference.

## Goals / Non-Goals

**Goals:**
- Extract `schema` and `table_name` from `<relation type="table">` elements in the Tableau XML.
- Propagate these through `DatasourceInventory` → `NormalizedDatasource` → renderer.
- Build a properly qualified `sql_table_name` in LookML output (e.g., `PUBLIC.ORDERS`).
- Handle the fallback gracefully: when `<relation>` is absent (e.g., CSV datasources), fall back to `dbname` then to `name` with a warning.

**Non-Goals:**
- Handling multi-table joins within a single datasource (i.e., `<relation type="join">`). These require a separate join-modeling feature.
- Parsing custom SQL datasources (`<relation type="text">`). These will be flagged as needing human review.
- Three-part naming (`database.schema.table`) — only `schema.table` for now since `dbname` maps to the Looker `connection:` parameter in the model file.

## Decisions

### Decision 1: Parse only `<relation type="table">` for `sql_table_name`

Tableau `<connection>` elements can contain multiple `<relation>` children for joins. We parse only the first `<relation>` with `type="table"` to extract the primary table. Multi-table and custom SQL relations are out of scope.

**Alternatives considered:**
- Parse all relation types and model them — too complex for this fix, and join handling is a separate concern.
- Use `dbname` as the table name — this is the current (broken) behavior.

### Decision 2: Strip brackets from `table` attribute and split on `.`

The `table` attribute format is `[SCHEMA].[TABLE]`. We strip brackets and split on `.` to get `schema` and `table_name` separately. If there's no `.`, the whole value becomes `table_name` with `schema=None`.

**Alternatives considered:**
- Store the raw bracketed value — LookML doesn't use bracket notation, so we'd have to strip later anyway.
- Regex parse — simple split is sufficient given Tableau's consistent format.

### Decision 3: `sql_table_name` = `schema.table_name` when both present

In the renderer, if both `schema` and `table_name` are present, emit `sql_table_name: SCHEMA.TABLE ;;`. If only `table_name`, emit just the table. If neither, fall back to `ds.name` with a warning.

### Decision 4: Add fields as Optional to preserve backward compatibility

Both `DatasourceInventory` and `NormalizedDatasource` get `schema: Optional[str] = None` and `table_name: Optional[str] = None`. Existing tests and fixtures that lack `<relation>` elements continue to work via `None` defaults.

## Risks / Trade-offs

- **Fixture coverage**: Existing test fixtures don't have `<relation>` elements. New fixtures with realistic database connections are needed for positive-path tests. → Create targeted fixtures.
- **Custom SQL datasources**: `<relation type="text">` contains raw SQL, not a table name. → Emit a warning and skip `sql_table_name` extraction for these.
- **Multi-table datasources**: Datasources with joins have multiple `<relation>` children. → Only extract from the first `type="table"` relation; log a warning if multiple exist.
