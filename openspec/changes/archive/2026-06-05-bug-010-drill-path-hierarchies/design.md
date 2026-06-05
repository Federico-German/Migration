## Context

`<drill-paths>` is a child element of `<datasource>` in the TWB XML. The current `_extract_datasources()` loop calls `ds_el.findall("column")` and ignores all other children — `<drill-paths>` is silently skipped.

```xml
<datasource name="superstore">
  <column name="[Region]" .../>    <!-- currently extracted -->
  <drill-paths>                    <!-- currently ignored -->
    <drill-path name="Location">
      <field>[Region]</field>
      <field>[State]</field>
      <field>[City]</field>
    </drill-path>
  </drill-paths>
</datasource>
```

The gap is total: no model exists, no parsing happens, nothing flows downstream.

## Goals / Non-Goals

**Goals:**
- `DatasourceInventory` carries the raw drill-path data (name + ordered field list).
- `NormalizedDatasource` carries normalized hierarchies (snake_case field names).
- `render_view()` emits `set:` blocks and `drill_fields` on measures.
- Full TDD: tests written RED before any implementation.

**Non-Goals:**
- Semantic graph hierarchy nodes — not needed to fix the LookML output gap.
- LLM-driven measure↔hierarchy relevance matching — deterministic "all measures get all sets" is correct for a migration starting point.
- Validating that `set:` field references resolve to real dimensions in the validator.

## Data Flow

```
TWB XML
  └─ <datasource>
       └─ <drill-paths>
            └─ <drill-path name="Location">
                 <field>[Region]</field> ...
                           │
                           ▼
         DrillPathInventory(name="Location", fields=["[Region]", "[State]", "[City]"])
           on DatasourceInventory.drill_paths
                           │
                           ▼
         NormalizedHierarchy(name="location", label="Location",
                             field_names=["region", "state", "city"])
           on NormalizedDatasource.hierarchies
                           │
              ┌────────────┴─────────────┐
              ▼                          ▼
    set: location_drill {        measure: sales {
      fields: [region,             ...
               state,              drill_fields: [location_drill*]
               city]             }
    }
```

## Model Decisions

### Decision 1: `DrillPathInventory` as a standalone frozen Pydantic model

Consistent with `CalculatedFieldInventory` and `ParameterInventory`. Fields:
- `name: str` — raw Tableau drill-path name (e.g. `"Location"`)
- `fields: List[str]` — ordered bracket-notation field refs (e.g. `["[Region]", "[State]", "[City]"]`)

### Decision 2: `NormalizedHierarchy` on `NormalizedDatasource`

Fields:
- `name: str` — normalized snake_case identifier (e.g. `"location"`) — used as LookML `set:` name prefix
- `label: str` — original display name preserved
- `field_names: List[str]` — normalized snake_case field identifiers, in hierarchy order

Field name normalization reuses `normalize_identifier()` + `_strip_brackets()` already in `normalize.py`. Fields not found in the datasource's column list emit a warning and are **included as-is** (after normalization) — the `set:` block is still useful even if a field is later undefined.

### Decision 3: `set:` name pattern is `{hierarchy_name}_drill`

Examples: `location_drill`, `product_drill`. Collision resolution: if two datasources in the same workbook share a hierarchy name, they each emit their own `set:` in their own view — no conflict since views are separate files.

### Decision 4: All measures get all drill sets (deterministic)

`_render_field()` on the measure branch appends:
```lkml
drill_fields: [location_drill*, product_drill*]
```
...for each hierarchy on the datasource. If there are no hierarchies, the line is omitted (no change to existing output). This is the standard migration-tool approach — Looker users can prune post-import.

### Decision 5: `set:` blocks rendered before fields, after `sql_table_name`

Keeps the view's structural metadata (table name, sets) grouped at the top, before individual field definitions. Mirrors common LookML style.

## Risks / Trade-offs

- **Unknown field refs**: A drill-path field that has no matching `<column>` in the datasource gets normalized and emitted anyway. The `set:` block will reference an undefined dimension in Looker, which is a validator warning, not a hard error. A `warnings` entry is appended to inventory so the user is informed.
- **No measures in datasource**: `drill_fields` line is simply not emitted — handled naturally by the existing field loop.
- **Frozen models**: `DatasourceInventory` and `NormalizedDatasource` are frozen. The new fields get `default_factory=list` so existing construction sites require no changes.
