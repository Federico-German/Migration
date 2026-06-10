## MODIFIED Requirements

### Requirement: Generate LookML artifacts for supported objects

The system SHALL generate initial LookML files including a model file, one or more view files, explore definitions, dimensions, measures, date dimension groups, parameter blocks, and bin/tier dimensions for supported semantic objects. When the semantic layer contains `join_relationships`, the model file SHALL include `join:` blocks inside the appropriate explore definition with `relationship:` and `sql_on:` clauses. When a datasource has `custom_sql`, the view SHALL emit a `derived_table` block instead of `sql_table_name`.

#### Scenario: Data source produces a view file
- **WHEN** a table-like data source is processed
- **THEN** a LookML view file is generated under `output/lookml/views/` whose `sql_table_name` references the data source's extracted schema and table name (e.g., `PUBLIC.ORDERS`), falling back to the datasource name only when no table metadata is available

#### Scenario: Custom SQL data source produces a derived_table view
- **WHEN** a data source with `custom_sql="SELECT * FROM orders WHERE active = 1"` is processed
- **THEN** the generated view file contains a `derived_table: { sql: SELECT * FROM orders WHERE active = 1 ;; }` block and does NOT contain a `sql_table_name:` line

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
- **THEN** `parameter:` blocks appear after `sql_table_name` (or `derived_table`) and before any `dimension:`, `measure:`, or `dimension_group:` blocks

#### Scenario: Parameter-only view omits sql_table_name
- **WHEN** a view contains only `parameter:` blocks and no regular fields
- **THEN** the view file does not include a `sql_table_name:` line

#### Scenario: Liquid tags are preserved during field-reference substitution
- **WHEN** a SQL candidate contains `{% parameter name %}` liquid tags alongside bare column refs
- **THEN** `_tableau_refs_to_lookml()` converts bare column refs to `${field}` syntax but leaves `{% ... %}` content unchanged

#### Scenario: Static bin field renders as tier dimension
- **WHEN** a field has `calculation_class="bin"` with `bin_size=5297` and `bin_peg=0`
- **THEN** the view file contains a `dimension:` block with `type: tier`, a `tiers:` list computed from the bin size, `style: integer`, and `sql:` referencing the source column derived from the field's formula

#### Scenario: Dynamic bin field renders with liquid parameter SQL
- **WHEN** a field has `calculation_class="bin"` with `bin_size_parameter` resolving to a known parameter name
- **THEN** the view file contains a `dimension:` block with `type: number` and `sql:` using `FLOOR(... / {% parameter <name> %}) * {% parameter <name> %}`

#### Scenario: Renderer handles "parameter" lookml_type gracefully
- **WHEN** a field in the semantic model has `lookml_type="parameter"` and `is_parameter=True`
- **THEN** the renderer emits a `parameter:` block (via `is_parameter` check) and does not emit a `dimension:` or `measure:` block

#### Scenario: Multi-table datasource produces separate view files
- **WHEN** a datasource was split into tables Opportunities, Account, and Owned By
- **THEN** three separate `.view.lkml` files are generated: `opportunities.view.lkml`, `account.view.lkml`, and `owned_by.view.lkml`

#### Scenario: Model file includes join blocks for split datasources
- **WHEN** the semantic layer has `join_relationships` with Opportunities as the primary view joining Account
- **THEN** the `migrated.model.lkml` contains an `explore: opportunities` block with a nested `join: account { relationship: many_to_one  sql_on: ... ;; }` block

#### Scenario: Single-table model file has no join blocks (unchanged)
- **WHEN** the semantic layer has no `join_relationships`
- **THEN** the model file contains simple `explore:` blocks with no `join:` children, identical to current behavior

### Requirement: Organize LookML into a project-like structure

The system SHALL write LookML artifacts under a project-like folder structure with `models/` and `views/` subfolders.

#### Scenario: Output folder structure
- **WHEN** a migration run completes
- **THEN** `output/lookml/models/migrated.model.lkml` exists and `output/lookml/views/` contains one `*.view.lkml` per generated view

#### Scenario: Split datasource views are in the views folder
- **WHEN** a multi-table datasource is split into 7 views
- **THEN** all 7 `.view.lkml` files are in `output/lookml/views/`
