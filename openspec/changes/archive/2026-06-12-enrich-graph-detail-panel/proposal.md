## Why

Clicking any node in the semantic graph shows only the node's name and type. The `DetailPanel` renders MetaRow components for ~13 properties (SQL, formula, datatype, connection, schema, etc.), but these are always empty because `SemanticNode` only carries `id`, `type`, `name`, `label` — no metadata is passed from the rich normalized models to the graph JSON. The existing `semantic-graph-viz` spec (lines 50–66) defines that clicking a datasource should show connection class, database, schema, table name, and field count, and clicking a field should show datatype, SQL, formula, etc., but none of this is implemented.

## What Changes

- **Backend: Attach metadata to `SemanticNode`** — Add a `metadata: dict` field and populate it in `build_graph()` with type-specific properties from the normalized models (datasource connection info, field formula/datatype/role, worksheet mark type, dashboard worksheet count, etc.).
- **Backend: Serialize metadata in graph JSON** — `to_json()` and the `GET /graph` endpoint already pass through the full node dict, so adding `metadata` to the model is sufficient.
- **Frontend: Richer type-specific detail panel** — Replace the flat MetaRow list with type-specific sections so each node type displays its relevant metadata (connections section for datasources, formula section for fields, etc.).
- **Frontend: Show connected nodes** — Use edge data already available in the graph to display incoming/outgoing connections (e.g., "used by 3 worksheets" for a field, "contains 23 fields" for a datasource).

## Capabilities

### New Capabilities
- `graph-node-metadata`: Backend enrichment of semantic graph nodes with metadata from normalized models, and frontend rendering of type-specific detail panels with connection context.

### Modified Capabilities
- `semantic-graph-viz`: The existing spec already requires rich detail panels (scenarios "Click a field node" and "Click a datasource node") but the implementation is incomplete. This change fulfills those requirements and extends them to all node types.

## Impact

- **Backend**: `src/tableau_migrate/semantic/graph.py` — `SemanticNode` model and `build_graph()` function.
- **Frontend**: `ui/components/graph/DetailPanel.tsx` — primary UI changes. `ui/lib/graphTransform.ts` — already spreads `n.metadata`, will now receive actual data.
- **Serialization**: `semantic_graph.json` output files will grow slightly with per-node metadata dicts.
- **Tests**: Existing `build_graph` unit tests need updating for the new metadata field. New unit tests for metadata correctness per node type.
- **No breaking changes**: The metadata field defaults to `{}`, so existing graph JSONs without it remain compatible.

## Non-goals

- Changing the graph layout algorithms or node visual rendering (colors, shapes).
- Adding new API endpoints — the existing `/graph` and `/model` endpoints are sufficient.
- Interactive editing of non-field metadata (e.g., editing datasource connection info).
- Changing how enriched model data (confidence, lookml_type) flows — that path already works.
