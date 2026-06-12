## 1. Backend: Add metadata to SemanticNode

- [x] 1.1 Write tests for `SemanticNode.metadata` field — verify it serializes to JSON, defaults to `{}`, and round-trips correctly (`tests/unit/test_semantic_graph.py`)
- [x] 1.2 Add `metadata: Dict[str, Any] = Field(default_factory=dict)` to `SemanticNode` in `src/tableau_migrate/semantic/graph.py`
- [x] 1.3 Update `to_json()` if needed to include metadata in serialized output (verify via test from 1.1)

## 2. Backend: Populate metadata in build_graph()

- [x] 2.1 Write tests for metadata population per node type: workbook, datasource, field, parameter field, worksheet, dashboard, hierarchy — each asserting the expected metadata keys and values (`tests/unit/test_semantic_graph.py`)
- [x] 2.2 Write test for null-value omission: datasource with `connection_class=None` should not have that key in metadata
- [x] 2.3 Populate workbook node metadata in `build_graph()`: `source_type`, `datasource_count`, `worksheet_count`, `dashboard_count` (`src/tableau_migrate/semantic/graph.py`)
- [x] 2.4 Populate datasource node metadata: `connection_class`, `database`, `schema_name`, `table_name`, `custom_sql`, `source_table`, `server`, `field_count`, `hierarchy_count`
- [x] 2.5 Populate field node metadata: `datatype`, `role`, `formula`, `aggregation`, `is_parameter`, `calculation_class`, `referenced_fields`, `original_tableau_name`; additionally `param_domain_type`, `param_default_value` for parameter fields
- [x] 2.6 Populate worksheet node metadata: `datasource_name`, `mark_type`, `used_field_count`
- [x] 2.7 Populate dashboard node metadata: `worksheet_count`, `worksheet_names`
- [x] 2.8 Populate hierarchy node metadata: `field_names`
- [x] 2.9 Update existing `build_graph` snapshot/assertion tests to account for new metadata field

## 3. Frontend: Update graphTransform for metadata compatibility

- [x] 3.1 Ensure `GraphNode.metadata` defaults to `{}` in `graphTransform.ts` when the key is missing from JSON (`ui/lib/graphTransform.ts`)
- [x] 3.2 Verify the spread order `...n.metadata, ...enrichedData` so enriched model data (confidence, lookml_type) takes precedence

## 4. Frontend: Type-specific DetailPanel sections

- [x] 4.1 Refactor `DetailPanel.tsx` to render type-specific sections based on `nodeType` — workbook summary, datasource connection info, field formula/classification, worksheet mark type, dashboard worksheet list, hierarchy field list (`ui/components/graph/DetailPanel.tsx`)
- [x] 4.2 Style formula display as a code block for field nodes
- [x] 4.3 Ensure empty metadata (old graph JSONs) renders gracefully — only name and type shown, no empty sections

## 5. Frontend: Connected-nodes section

- [x] 5.1 Pass `edges` array from `SemanticGraph.tsx` to `DetailPanel` as a new prop (`ui/components/graph/SemanticGraph.tsx`)
- [x] 5.2 Compute and display connected-nodes summary in `DetailPanel` — group by edge type, show counts and labels (e.g., "Contains: 15 fields", "Used by: Sheet1, Sheet2") (`ui/components/graph/DetailPanel.tsx`)
- [x] 5.3 Hide the Connections section when the node has no incoming or outgoing edges

## 6. Verification

- [x] 6.1 Run backend tests: `pytest tests/unit/test_semantic_graph.py -v`
- [ ] 6.2 Run a sample migration and verify `semantic_graph.json` contains metadata per node
- [ ] 6.3 Open the graph UI, click each node type, and verify the detail panel shows rich metadata and connections
