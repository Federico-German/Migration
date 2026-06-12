## MODIFIED Requirements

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
