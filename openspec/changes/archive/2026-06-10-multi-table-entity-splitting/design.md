## Context

When a Tableau datasource joins multiple physical tables, the current pipeline extracts all columns into a single `DatasourceInventory` and normalizes them into one `NormalizedDatasource`. This produces a single LookML view with hundreds of columns from unrelated tables — the "flat model" problem. The Salesforce fixture (`salesforce_open_pipeline.twbx`) has 7 joined tables with 336 columns, all flattened.

The Tableau XML already contains all necessary information:
- `<relation type='join'>` elements with nested join trees and ON clauses
- `<cols>` map entries mapping display names to `[Table].[PhysicalField]`
- `metadata-records` with `parent-name` indicating the owning table

v1 solved this in `builder.py` by splitting at the semantic model layer. We adapt the same approach to v2's architecture, splitting at normalization time and enhancing with the `<cols>` map that v1 missed.

### Current data flow (single-table case, unchanged)

```
XML → extractor.py → DatasourceInventory → normalize.py → NormalizedDatasource
                                                               ↓
                                              baseline.py → EnrichedSemanticModel
                                                               ↓
                                              renderer.py → ViewArtifact
                                                               ↓
                                              writer.py → .view.lkml + .model.lkml
```

### New data flow (multi-table case)

```
XML → extractor.py → DatasourceInventory
                        ├── .joins: list[JoinInventory]        ← NEW
                        └── .cols_map: dict[str, str]          ← NEW
                              ↓
                     normalize.py (_split_by_joins)
                        ├── NormalizedDatasource (Table A)     ← one per physical table
                        ├── NormalizedDatasource (Table B)
                        └── ...
                              ↓
                     NormalizedSemanticLayer
                        ├── .datasources: [A, B, ...]
                        └── .join_relationships: [...]         ← NEW
                              ↓
                     baseline.py → EnrichedSemanticModel
                        ├── views: [ViewA, ViewB, ...]         ← one per split DS
                        └── relationships: [join-derived, ...]
                              ↓
                     renderer.py → ViewArtifact per view       (unchanged per-view)
                              ↓
                     writer.py → multiple .view.lkml
                              + .model.lkml with join blocks
```

## Goals / Non-Goals

**Goals:**
- Extract join tree structure and column-to-table ownership from Tableau XML
- Split joined datasources into per-table `NormalizedDatasource` objects at normalization time
- Produce correct multi-view LookML with `join:` blocks in explores
- Assign columns to their owning table using the `<cols>` map (more accurate than v1's bracket-matching alone)
- Transform `[Table].[Field]` ON clauses to `${view.field}` LookML syntax
- Maintain backward compatibility: single-table datasources are completely unaffected

**Non-Goals:**
- LLM-based relationship inference (already exists, orthogonal)
- Rewriting cross-table calculated field formulas to `${view.field}` references
- Custom SQL datasource splitting (separate improvement)
- Join cardinality inference beyond static join-type mapping

## Decisions

### D1: Split at normalization, not extraction

**Decision:** `_normalize_datasources()` splits joined datasources into multiple `NormalizedDatasource` objects. The extractor captures raw join metadata and `<cols>` map on `DatasourceInventory` but does not split.

**Alternatives considered:**
- *Split at extraction:* Would emit multiple `DatasourceInventory` per Tableau datasource, breaking the 1:1 mapping. Calculated fields that reference fields from other tables would need cross-datasource resolution at extraction time.
- *Split at baseline:* Leaves `NormalizedDatasource` flat, pushing complexity into `baseline.py` which is already complex.

**Rationale:** Extraction captures raw Tableau structure faithfully. Normalization is already the layer that resolves names, assigns IDs, and handles collision resolution — splitting by table ownership is a natural fit. Baseline then receives pre-split datasources and works per-view as it does today.

### D2: Three-tier column ownership resolution

**Decision:** Column-to-table ownership uses three signals in priority order:
1. **`<cols>` map** — `key=[Display Name]` → `value=[Table].[PhysicalField]` (most authoritative)
2. **`metadata-records` parent** — `local-name` → `parent-name` (second signal)
3. **Bracket-qualified name** — `[Table].[Field]` pattern in column name (v1's approach)

Fallback: unresolvable columns go to the primary table (root of the join tree) with a warning.

**Alternatives considered:**
- *Bracket matching only (v1 approach):* Misses columns like `[Account Fax]` whose table ownership is only in `<cols>` map.
- *`<cols>` map only:* Not all datasources have a `<cols>` element.

**Rationale:** Using all three signals maximizes coverage. The `<cols>` map is the most reliable because Tableau generates it explicitly. The priority order means we get correct results even if only one signal is available.

### D3: Join relationships stored on NormalizedSemanticLayer

**Decision:** Add a `join_relationships` field to `NormalizedSemanticLayer` (list of a new `NormalizedJoinRelationship` model). These are deterministic joins extracted from XML, distinct from LLM-inferred `RelationshipSchema`.

**Alternatives considered:**
- *Store on individual NormalizedDatasource:* Relationships are between datasources, not within one — awkward ownership.
- *Only emit in baseline:* Loses the information for graph building and reporting.

**Rationale:** The semantic layer already aggregates datasources and is the right scope for cross-datasource relationships.

### D4: Cross-table calculated fields anchor to primary table

**Decision:** Calculated fields that cannot be resolved to a single table (because they reference fields from multiple tables, or are unqualified) are assigned to the primary table (join-tree root) with a warning.

**Alternatives considered:**
- *Rewrite formulas to cross-view references:* Complex, error-prone, and would need formula-level understanding of which `[Field]` maps to which table.
- *Flag for human review only:* Loses the field entirely from generated output.

**Rationale:** Matches v1's proven approach. The field is still generated (with `${TABLE}.field` SQL), and the warning tells the user it may need manual adjustment. The LLM enrichment phase can improve on this.

### D5: ON clause transformation via regex

**Decision:** Reuse v1's regex approach: `[Table].[Field]` → `${view.field}` substitution in ON clauses using a table-to-view-name map.

```
_TABLEAU_REF_RE = re.compile(r"\[(?P<tbl>[^\]]+)\]\.\[(?P<col>[^\]]+)\]")
```

**Rationale:** Simple, proven, covers all observed ON clause formats in test fixtures.

### D6: Join type to cardinality mapping

**Decision:** Static map from Tableau join type to LookML relationship:

| Tableau join | LookML relationship |
|---|---|
| inner | many_to_one |
| left | many_to_one |
| right | many_to_one |
| full | full_outer |
| cross | many_to_many |

**Rationale:** Matches v1. Conservative default (`many_to_one`) is safe — the LLM can refine cardinality during the analyze phase.

### D7: Recursive join tree flattening

**Decision:** The `<relation type='join'>` tree is flattened to a list of `JoinInventory` objects during extraction. Each join node becomes one `JoinInventory(left_table, right_table, join_type, on_clause)`. The primary table is the deepest left-most leaf of the tree.

**Rationale:** Matches v1's `_parse_joins()` + `_extract_table_name()` approach, which handles both flat (2 direct table children) and nested (1 table + 1 join child) structures correctly. The Salesforce fixture's 12-level deep nested tree produces 7 flat join entries.

## Risks / Trade-offs

- **[Risk] `<cols>` map absent in some Tableau versions** → Mitigation: Fall back to bracket matching + metadata-records. All three tiers are optional.
- **[Risk] Calculated field formulas reference bare `[FieldName]` without table prefix** → Mitigation: Assign to primary table with warning. The LLM can redistribute during enrichment.
- **[Risk] Duplicate table names across joins (e.g., two User joins aliased as "Owned By" and "Manager")** → Mitigation: `resolve_collisions()` already handles name dedup. Use Tableau's `name` attribute (the alias), not the physical `table` attribute, as the view name.
- **[Risk] Parameters datasource has no joins** → Mitigation: Parameters datasource is already filtered out (has `param-domain-type` on all columns). No change needed.
- **[Risk] Breaking change for normalized model consumers** → Mitigation: New fields are optional (default empty list). Single-table datasources produce identical output. Only multi-table datasources see new behavior.

## Open Questions

None — all design decisions are resolved based on v1's proven patterns and our exploration of the Salesforce fixture.
