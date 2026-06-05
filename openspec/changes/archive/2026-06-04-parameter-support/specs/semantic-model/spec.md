## MODIFIED Requirements

### Requirement: Build a semantic graph from the normalized representation

The system SHALL build a semantic graph whose node types include workbook, dashboard, worksheet, data source, table, field, calculated field, parameter, and filter, and whose edge types include dashboard-contains-worksheet, worksheet-uses-field, calculated-field-depends-on-field, data-source-contains-field, data-source-references-table, field-belongs-to-data-source, calculated-field-depends-on-parameter (cross-datasource), and parameter-used-by-calculated-field (when detectable).

#### Scenario: Expected nodes exist
- **WHEN** a normalized workbook is converted into a semantic graph
- **THEN** every workbook, dashboard, worksheet, data source, table, field, calculated field, parameter, and filter present in the normalized model exists as a node in the graph

#### Scenario: Dashboard-to-worksheet edges exist
- **WHEN** a dashboard contains a worksheet
- **THEN** the graph contains a `dashboard_contains_worksheet` edge from the dashboard node to the worksheet node

#### Scenario: Worksheet-to-field edges exist
- **WHEN** a worksheet uses a field
- **THEN** the graph contains a `worksheet_uses_field` edge from the worksheet node to the field node

#### Scenario: Calculated-field dependencies are edges
- **WHEN** a calculated field references another field by name within the same datasource
- **THEN** the graph contains a `calculated_field_depends_on_field` edge from the calculated field to each referenced field

#### Scenario: Cross-datasource parameter dependencies are edges
- **WHEN** a calculated field in one datasource references a parameter that lives in a different datasource (e.g., the Parameters datasource)
- **THEN** the graph contains a `calculated_field_depends_on_parameter` edge from the calculated field to the parameter field node

#### Scenario: Parameter dependency edge is not silently dropped
- **WHEN** a calculated field has `referenced_fields` containing `"[Parameter 1]"` and `Parameter 1` exists in the `Parameters` datasource
- **THEN** the graph contains an edge for that dependency (the lookup falls back to a global cross-datasource index when the same-datasource lookup fails)

## ADDED Requirements

### Requirement: NormalizedField carries parameter metadata

The system SHALL propagate parameter identity through the normalized model via optional fields on `NormalizedField`: `is_parameter`, `param_domain_type`, `param_default_value`, `param_allowed_values`, `param_range`.

#### Scenario: Parameter field is flagged
- **WHEN** a `ParameterInventory` is normalized
- **THEN** the resulting `NormalizedField` has `is_parameter=True` and the corresponding `param_domain_type`, `param_default_value`, etc. populated

#### Scenario: Non-parameter fields are unchanged
- **WHEN** a regular field or calculated field is normalized
- **THEN** `is_parameter` is `False` and all `param_*` fields are `None`
