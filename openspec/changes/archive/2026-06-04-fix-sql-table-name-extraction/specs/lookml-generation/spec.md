## MODIFIED Requirements

### Requirement: Generate LookML artifacts for supported objects

The system SHALL generate initial LookML files including a model file, one or more view files, explore definitions, dimensions, measures, and date dimension groups for supported semantic objects.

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
