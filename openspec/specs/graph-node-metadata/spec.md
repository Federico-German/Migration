## ADDED Requirements

### Requirement: Semantic graph nodes carry type-specific metadata
`build_graph()` SHALL populate `SemanticNode.metadata` with type-specific properties from the normalized models so that downstream consumers (UI, exports) have access to rich node information without additional API calls.

#### Scenario: Workbook node metadata
- **GIVEN** a `NormalizedSemanticLayer` with `source_type="workbook"`, 2 datasources, 3 worksheets, and 1 dashboard
- **WHEN** `build_graph()` constructs the workbook node
- **THEN** the node's `metadata` dict contains `{"source_type": "workbook", "datasource_count": 2, "worksheet_count": 3, "dashboard_count": 1}`

#### Scenario: Datasource node metadata
- **GIVEN** a `NormalizedDatasource` with `connection_class="sqlserver"`, `dbname="SalesDB"`, `db_schema="dbo"`, `table_name="Orders"`, 15 fields, and 2 hierarchies
- **WHEN** `build_graph()` constructs the datasource node
- **THEN** the node's `metadata` dict contains `{"connection_class": "sqlserver", "database": "SalesDB", "schema_name": "dbo", "table_name": "Orders", "field_count": 15, "hierarchy_count": 2}` and also includes `server`, `custom_sql`, and `source_table` when they are non-null

#### Scenario: Field node metadata
- **GIVEN** a `NormalizedField` with `datatype="real"`, `role="measure"`, `formula="SUM([Sales])"`, `aggregation="sum"`, `is_parameter=False`, `calculation_class="arithmetic"`
- **WHEN** `build_graph()` constructs the field node
- **THEN** the node's `metadata` dict contains `{"datatype": "real", "role": "measure", "formula": "SUM([Sales])", "aggregation": "sum", "is_parameter": false, "calculation_class": "arithmetic"}`

#### Scenario: Parameter field metadata
- **GIVEN** a `NormalizedField` with `is_parameter=True`, `param_domain_type="range"`, `param_default_value="10"`
- **WHEN** `build_graph()` constructs the field node
- **THEN** the node's `metadata` dict additionally contains `{"is_parameter": true, "param_domain_type": "range", "param_default_value": "10"}`

#### Scenario: Worksheet node metadata
- **GIVEN** a `NormalizedWorksheet` with `datasource_name="orders"`, `mark_type="bar"`, and 5 used field names
- **WHEN** `build_graph()` constructs the worksheet node
- **THEN** the node's `metadata` dict contains `{"datasource_name": "orders", "mark_type": "bar", "used_field_count": 5}`

#### Scenario: Dashboard node metadata
- **GIVEN** a `NormalizedDashboard` with 3 worksheet names `["Sheet1", "Sheet2", "Sheet3"]`
- **WHEN** `build_graph()` constructs the dashboard node
- **THEN** the node's `metadata` dict contains `{"worksheet_count": 3, "worksheet_names": ["Sheet1", "Sheet2", "Sheet3"]}`

#### Scenario: Hierarchy node metadata
- **GIVEN** a `NormalizedHierarchy` with `field_names=["country", "state", "city"]`
- **WHEN** `build_graph()` constructs the hierarchy node
- **THEN** the node's `metadata` dict contains `{"field_names": ["country", "state", "city"]}`

#### Scenario: Null metadata values are omitted
- **GIVEN** a `NormalizedDatasource` with `connection_class=None` and `dbname=None`
- **WHEN** `build_graph()` constructs the datasource node
- **THEN** the `metadata` dict does NOT contain keys `connection_class` or `database`

#### Scenario: Backward compatibility with missing metadata
- **GIVEN** a `semantic_graph.json` file produced before this change (nodes have no `metadata` key)
- **WHEN** the frontend loads and transforms the graph
- **THEN** the transform succeeds with `metadata` defaulting to `{}` and the `DetailPanel` renders without errors

### Requirement: Detail panel displays type-specific metadata sections
The `DetailPanel` component SHALL render contextually relevant metadata sections based on the node type, rather than a flat list of potentially empty rows.

#### Scenario: Datasource detail panel shows connection info
- **GIVEN** a datasource node is selected with `metadata.connection_class="sqlserver"`, `metadata.database="SalesDB"`, `metadata.schema_name="dbo"`, `metadata.table_name="Orders"`
- **WHEN** the `DetailPanel` renders
- **THEN** the panel displays a "Connection" section showing connection class, database, schema, and table name

#### Scenario: Field detail panel shows formula and classification
- **GIVEN** a field node is selected with `metadata.formula="SUM([Sales])"`, `metadata.datatype="real"`, `metadata.role="measure"`
- **WHEN** the `DetailPanel` renders
- **THEN** the panel displays a section with the formula in a code-styled block, and metadata rows for datatype and role

#### Scenario: Worksheet detail panel shows mark type and field usage
- **GIVEN** a worksheet node is selected with `metadata.mark_type="bar"`, `metadata.used_field_count=12`
- **WHEN** the `DetailPanel` renders
- **THEN** the panel displays the mark type and a count of used fields

#### Scenario: Dashboard detail panel shows contained worksheets
- **GIVEN** a dashboard node is selected with `metadata.worksheet_count=3`, `metadata.worksheet_names=["Sheet1", "Sheet2", "Sheet3"]`
- **WHEN** the `DetailPanel` renders
- **THEN** the panel displays the worksheet count and lists the worksheet names

#### Scenario: Workbook detail panel shows summary counts
- **GIVEN** a workbook node is selected with `metadata.source_type="workbook"`, `metadata.datasource_count=2`, `metadata.worksheet_count=5`, `metadata.dashboard_count=1`
- **WHEN** the `DetailPanel` renders
- **THEN** the panel displays a summary section showing counts of datasources, worksheets, and dashboards

#### Scenario: Empty metadata renders gracefully
- **GIVEN** a node is selected with no metadata (e.g., from an old graph JSON)
- **WHEN** the `DetailPanel` renders
- **THEN** only the node name and type are displayed, with no empty sections or errors

### Requirement: Detail panel shows connected nodes summary
The `DetailPanel` SHALL display a "Connections" section summarizing the selected node's incoming and outgoing graph relationships using edge data.

#### Scenario: Field node shows parent datasource and consuming worksheets
- **GIVEN** a field node `profit_ratio` with edges: `orders ──datasource_contains_field──► profit_ratio` and `sheet1 ──worksheet_uses_field──► profit_ratio`
- **WHEN** the `DetailPanel` renders for `profit_ratio`
- **THEN** the panel shows a "Connections" section listing "Contained in: orders" and "Used by: sheet1"

#### Scenario: Datasource node shows contained fields count
- **GIVEN** a datasource node `orders` with 15 outgoing `datasource_contains_field` edges
- **WHEN** the `DetailPanel` renders for `orders`
- **THEN** the panel shows "Contains: 15 fields"

#### Scenario: Node with no connections
- **GIVEN** an orphan node with no incoming or outgoing edges
- **WHEN** the `DetailPanel` renders
- **THEN** the "Connections" section is not displayed
