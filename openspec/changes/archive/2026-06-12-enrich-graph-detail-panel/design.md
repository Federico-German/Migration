## Context

The semantic graph visualization (`/explore/{id}/graph`) renders a React Flow graph from `semantic_graph.json`. Clicking a node opens a `DetailPanel` that currently shows only the node's **name** and **type** because `SemanticNode` (Pydantic model in `graph.py`) only carries `id`, `type`, `name`, `label`.

The rich normalized models (`NormalizedDatasource`, `NormalizedField`, `NormalizedWorksheet`, `NormalizedDashboard`) contain extensive metadata that's discarded when `build_graph()` creates `SemanticNode` instances.

The frontend's `graphTransform.ts` already spreads `...n.metadata` into node data, and `DetailPanel.tsx` already renders MetaRow components for properties like SQL, formula, connection — they're just always empty.

Data flow (current):
```
NormalizedSemanticLayer ──► build_graph() ──► SemanticNode(id,type,name,label)
                                                       │
                                              to_json() │  ← metadata lost here
                                                       ▼
                                            semantic_graph.json
                                                       │
                           GET /api/migrations/{id}/graph
                                                       │
                                                       ▼
                              graphTransform.ts ──► ...n.metadata (undefined)
                                                       │
                                                       ▼
                                         DetailPanel ──► MetaRow (empty)
```

Data flow (proposed):
```
NormalizedSemanticLayer ──► build_graph() ──► SemanticNode(id,type,name,label,metadata={...})
                                                       │
                                              to_json() │  ← metadata preserved
                                                       ▼
                                            semantic_graph.json
                                                       │
                           GET /api/migrations/{id}/graph
                                                       │
                                                       ▼
                              graphTransform.ts ──► ...n.metadata {connection_class, ...}
                                                       │
                                                       ▼
                                         DetailPanel ──► type-specific sections
```

## Goals / Non-Goals

**Goals:**
- Populate `SemanticNode.metadata` per node type with all relevant properties from normalized models
- Render type-specific detail panel sections so each node type shows its meaningful data
- Show connected-node summary (e.g. "used by 3 worksheets") using edge data already in the graph
- Maintain backward compatibility with existing `semantic_graph.json` files (empty metadata = no crash)

**Non-Goals:**
- Changing graph layout, node rendering, or edge visualization
- Adding new API endpoints or changing the enrichment data flow (confidence/lookml_type from `/model`)
- Editing non-field metadata from the panel
- Showing full nested field lists inside datasource panels (just counts)

## Decisions

### Decision 1: Add `metadata: Dict[str, Any]` to `SemanticNode`

**Choice**: Add an optional dict field rather than typed per-node-type models.

**Rationale**: `SemanticNode` is a shared model for all node types. Adding a generic dict keeps the model simple and avoids a class hierarchy. The metadata content varies by node type (datasource has connection info, field has formula, etc.) so a dict is the natural fit. Default `{}` ensures backward compatibility.

**Alternatives considered**:
- Typed union of per-node models — overengineered for a metadata bag, harder to serialize
- Separate metadata endpoint — unnecessary network round-trip; data is already available at graph build time

### Decision 2: Populate metadata in `build_graph()` from normalized models

**Choice**: Enrich nodes at graph construction time in `build_graph()`, not at API serving time.

**Rationale**: `build_graph()` already has access to the full `NormalizedSemanticLayer`. Adding metadata here means it's persisted in `semantic_graph.json` and requires no API changes. The existing `GET /graph` endpoint serves the JSON as-is.

Metadata per node type:

| Node Type  | Metadata Keys                                                              |
|------------|---------------------------------------------------------------------------|
| workbook   | `source_type`, `datasource_count`, `worksheet_count`, `dashboard_count`   |
| datasource | `connection_class`, `database`, `schema_name`, `table_name`, `custom_sql`, `source_table`, `server`, `field_count`, `hierarchy_count` |
| field      | `datatype`, `role`, `formula`, `aggregation`, `is_parameter`, `calculation_class`, `referenced_fields`, `original_tableau_name` |
| worksheet  | `datasource_name`, `mark_type`, `used_field_count`                        |
| dashboard  | `worksheet_count`, `worksheet_names`                                      |
| hierarchy  | `field_names`                                                             |

### Decision 3: Type-specific `DetailPanel` sections

**Choice**: Conditional rendering blocks in `DetailPanel.tsx` based on `nodeType`, rather than creating separate panel components per type.

**Rationale**: The panel structure (header + scrollable body + optional edit section) is shared. Only the content sections differ. Conditional blocks within a single component keep the code collocated and easy to maintain. If complexity grows, extraction into subcomponents is straightforward later.

### Decision 4: Connected-nodes section using edge data

**Choice**: Compute connected nodes in the `DetailPanel` by accepting edges as a prop and filtering by selected node ID.

**Rationale**: The graph edges are already loaded in `SemanticGraph` component state. Passing them to `DetailPanel` is trivial. This avoids a separate API call and gives instant results. The display will show edge counts grouped by relationship type (e.g., "Contains 23 fields", "Used by 2 worksheets").

## Risks / Trade-offs

- **Increased `semantic_graph.json` size** → Metadata adds ~100-200 bytes per node. For a typical workbook with ~50 nodes, this is ~10KB — negligible. No mitigation needed.
- **Field metadata overlap with enriched model data** → Fields already get `confidence` and `lookml_type` from the model endpoint. The graph metadata will add `datatype`, `formula`, etc. These don't overlap. The `graphTransform.ts` spread order (`...n.metadata, ...enrichedData`) ensures enriched data wins if there were a conflict.
- **Existing snapshot tests** → `build_graph` tests that snapshot `to_json()` output will need updating for the new metadata field. Straightforward but must not be forgotten.
- **Empty metadata on old runs** → Old `semantic_graph.json` files won't have metadata. The frontend already guards with `MetaRow` returning null for undefined values. The `graphTransform` `GraphNode.metadata` type should default to `{}`.
