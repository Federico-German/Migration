## ADDED Requirements

### Requirement: Render semantic graph as interactive node graph
The semantic graph visualization SHALL render the `semantic_graph.json` data as an interactive node-edge diagram using React Flow with ELK layout.

#### Scenario: Render a basic graph
- **GIVEN** a semantic graph JSON with nodes (workbook, 2 datasources, 10 fields) and edges (datasource_contains_field)
- **WHEN** the graph component mounts
- **THEN** React Flow renders all nodes and edges with ELK hierarchical layout applied

#### Scenario: Custom node styles per type
- **GIVEN** the graph contains nodes of types workbook, dashboard, worksheet, datasource, field, and hierarchy
- **WHEN** the graph is rendered
- **THEN** each node type has a distinct visual style (color, icon, shape) making types immediately distinguishable

### Requirement: Filter nodes by type
The graph SHALL provide toggle controls to show/hide nodes by their type.

#### Scenario: Hide field nodes
- **GIVEN** a rendered graph with 5 datasource nodes and 40 field nodes
- **WHEN** the user unchecks the "Field" filter toggle
- **THEN** all field nodes and their connected edges are hidden, leaving only datasource, worksheet, dashboard, and workbook nodes visible

#### Scenario: Re-show hidden nodes
- **GIVEN** field nodes are currently hidden
- **WHEN** the user re-checks the "Field" filter toggle
- **THEN** all field nodes and their edges reappear in their previous positions

### Requirement: Filter edges by type
The graph SHALL provide a dropdown to filter visible edges by relationship type.

#### Scenario: Show only dependency edges
- **GIVEN** a graph with edges of types `datasource_contains_field`, `calculated_field_depends_on_field`, and `worksheet_uses_field`
- **WHEN** the user selects "Dependencies only" from the edge filter
- **THEN** only `calculated_field_depends_on_field` and `calculated_field_depends_on_parameter` edges are visible

### Requirement: Multiple layout modes
The graph SHALL support switching between layout algorithms.

#### Scenario: Switch to force-directed layout
- **GIVEN** the graph is rendered with hierarchical (ELK) layout
- **WHEN** the user selects "Force-directed" from the layout dropdown
- **THEN** the graph re-layouts using a force-directed algorithm with animated transition

#### Scenario: Switch to grouped-by-datasource layout
- **GIVEN** the graph is rendered with hierarchical layout
- **WHEN** the user selects "Grouped" from the layout dropdown
- **THEN** field nodes are visually grouped inside their parent datasource node as a compound/container node

### Requirement: Click node to inspect details
Clicking a node SHALL open a detail panel showing all metadata for that entity, organized into type-specific sections with a connected-nodes summary.

#### Scenario: Click a field node
- **GIVEN** a rendered graph with field node `profit_ratio`
- **WHEN** the user clicks the `profit_ratio` node
- **THEN** a detail panel opens showing: name, datatype, role, formula (in code-styled block), aggregation, calculation class, LookML type, confidence (as colored badge), whether it needs human review, and a Connections section listing parent datasource and consuming worksheets

#### Scenario: Click a datasource node
- **GIVEN** a rendered graph with datasource node `orders`
- **WHEN** the user clicks the `orders` node
- **THEN** a detail panel opens showing: datasource name, connection class, database, schema, table name, field count, hierarchy count, and a Connections section listing contained fields count

#### Scenario: Click a worksheet node
- **GIVEN** a rendered graph with worksheet node `sales_sheet`
- **WHEN** the user clicks the `sales_sheet` node
- **THEN** a detail panel opens showing: worksheet name, mark type, datasource name, used field count, and a Connections section listing parent dashboard(s) and used fields

#### Scenario: Click a dashboard node
- **GIVEN** a rendered graph with dashboard node `sales_dashboard`
- **WHEN** the user clicks the `sales_dashboard` node
- **THEN** a detail panel opens showing: dashboard name, worksheet count, worksheet names list, and a Connections section

#### Scenario: Click a workbook node
- **GIVEN** a rendered graph with workbook node `10_multi_datasource`
- **WHEN** the user clicks the `10_multi_datasource` node
- **THEN** a detail panel opens showing: workbook name, source type, and summary counts of datasources, worksheets, and dashboards

#### Scenario: Click a hierarchy node
- **GIVEN** a rendered graph with hierarchy node `geography`
- **WHEN** the user clicks the `geography` node
- **THEN** a detail panel opens showing: hierarchy name, ordered list of field names in the drill path, and a Connections section listing parent datasource and contained fields

#### Scenario: Close detail panel
- **GIVEN** the detail panel is open
- **WHEN** the user clicks outside the panel or clicks a close button
- **THEN** the detail panel closes

### Requirement: Search nodes
The graph SHALL provide a search input that highlights matching nodes.

#### Scenario: Search by field name
- **GIVEN** a rendered graph with 40 nodes
- **WHEN** the user types "profit" in the search box
- **THEN** nodes whose name or label contains "profit" are highlighted and the viewport pans to center on the first match

#### Scenario: Clear search
- **GIVEN** a search is active with "profit" highlighting 3 nodes
- **WHEN** the user clears the search input
- **THEN** all node highlighting is removed

### Requirement: Color coding by confidence
Field nodes SHALL be color-coded based on their confidence score from the enriched model.

#### Scenario: High confidence field
- **GIVEN** a field node with confidence ≥ 0.85
- **WHEN** the graph is rendered
- **THEN** the field node has a green accent color

#### Scenario: Medium confidence field
- **GIVEN** a field node with confidence between 0.60 and 0.85
- **WHEN** the graph is rendered
- **THEN** the field node has a yellow/amber accent color

#### Scenario: Low confidence field
- **GIVEN** a field node with confidence < 0.60
- **WHEN** the graph is rendered
- **THEN** the field node has a red accent color

### Requirement: Edit field classification from graph
The detail panel for field nodes SHALL allow in-place editing of the LookML type classification.

#### Scenario: Change classification from detail panel
- **GIVEN** the detail panel is open for field `profit_ratio` with `lookml_type: "measure"`
- **WHEN** the user selects "dimension" from the LookML type dropdown and clicks "Save"
- **THEN** a `PUT /api/migrations/{id}/fields/profit_ratio` request is sent with `{"lookml_type": "dimension"}`
- **AND** the node's visual style updates to reflect the new classification

#### Scenario: Cancel edit
- **GIVEN** the user has changed the dropdown but not saved
- **WHEN** the user clicks "Cancel"
- **THEN** the dropdown reverts to the original value and no API call is made

### Requirement: Graph minimap
The graph SHALL display a minimap overlay showing the full graph extent with a viewport indicator.

#### Scenario: Minimap reflects viewport
- **GIVEN** the user has zoomed into a cluster of field nodes
- **WHEN** the minimap is visible
- **THEN** it shows the full graph as a thumbnail with a rectangle indicating the current viewport area

### Requirement: Full-page graph mode
The graph SHALL support expanding to full-page view at `/explore/{id}/graph`.

#### Scenario: Enter full-page mode
- **GIVEN** the user is on the explorer page with the graph tab active
- **WHEN** the user clicks the "Expand" button
- **THEN** the browser navigates to `/explore/{id}/graph` which renders the graph filling the entire viewport
