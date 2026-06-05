## MODIFIED Requirements

### Requirement: Generate LookML artifacts for supported objects

The system SHALL generate initial LookML files including a model file, one or more view files, explore definitions, dimensions, measures, date dimension groups, and parameter blocks for supported semantic objects.

#### Scenario: Data source produces a view file
- **WHEN** a table-like data source is processed
- **THEN** a LookML view file is generated under `output/lookml/views/` whose `sql_table_name` references the data source's extracted schema and table name (e.g., `PUBLIC.ORDERS`), falling back to the datasource name only when no table metadata is available

#### Scenario: Dimension field produces a LookML dimension
- **WHEN** a field is classified `dimension`
- **THEN** the corresponding view file contains a `dimension:` block with type matching the source field (e.g., `string`, `number`)

#### Scenario: Measure field produces a LookML measure
- **WHEN** a field is classified `measure` with a known aggregation
- **THEN** the corresponding view file contains a `measure:` block with the matching `type` (e.g., `sum`, `average`)

#### Scenario: Date field produces a LookML dimension_group
- **WHEN** a field is classified `date_dimension_group`
- **THEN** the corresponding view file contains a `dimension_group:` block of `type: time` with a `timeframes` list including at least `raw, date, week, month, quarter, year`

#### Scenario: Supported calculated measure produces SQL candidate
- **WHEN** a calculated field is classified `calculated_measure` and its translation succeeded
- **THEN** the view file contains a `measure:` block whose `sql:` clause uses LookML field references (e.g., `${total_profit} / NULLIF(${total_sales}, 0)`)

#### Scenario: Parameter produces a LookML parameter block
- **WHEN** a normalized field has `is_parameter=True`
- **THEN** the view file contains a `parameter:` block with the correct LookML type, `default_value`, and `allowed_value` blocks (for list parameters)

#### Scenario: Parameter blocks precede dimensions in view output
- **WHEN** a view contains both parameters and regular fields
- **THEN** `parameter:` blocks appear after `sql_table_name` and before any `dimension:`, `measure:`, or `dimension_group:` blocks

#### Scenario: Liquid tags are preserved during field-reference substitution
- **WHEN** a SQL candidate contains `{% parameter name %}` liquid tags alongside bare column refs
- **THEN** `_tableau_refs_to_lookml()` converts bare column refs to `${field}` syntax but leaves `{% ... %}` content unchanged
