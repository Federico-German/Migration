## ADDED Requirements

### Requirement: Extract custom SQL text from text relations

The system SHALL extract the SQL text content from `<relation type="text">` elements in Tableau datasource XML and store it on `DatasourceInventory.custom_sql`. When a datasource has only text relations (no table relations), `db_schema` and `table_name` SHALL remain `None` and the existing warning SHALL still be emitted.

#### Scenario: Custom SQL text is extracted from relation element
- **WHEN** a datasource contains `<relation type="text">SELECT * FROM orders WHERE active = 1</relation>`
- **THEN** `DatasourceInventory.custom_sql` equals `"SELECT * FROM orders WHERE active = 1"`

#### Scenario: Custom SQL and warning coexist
- **WHEN** a datasource contains only `<relation type="text">` and no `<relation type="table">`
- **THEN** `custom_sql` is populated, `db_schema` is `None`, `table_name` is `None`, and a warning containing "custom SQL" is emitted

#### Scenario: Table relation datasource has no custom SQL
- **WHEN** a datasource contains `<relation type="table">` and no `<relation type="text">`
- **THEN** `DatasourceInventory.custom_sql` is `None`

#### Scenario: Mixed relation types prefer table for schema/table but still extract SQL
- **WHEN** a datasource contains both `<relation type="table">` and `<relation type="text">`
- **THEN** `db_schema` and `table_name` are extracted from the table relation, and `custom_sql` is `None` (table relation takes precedence — the custom SQL is not the datasource's primary source)

### Requirement: Custom SQL flows through normalization

The system SHALL carry `custom_sql` from `DatasourceInventory` to `NormalizedDatasource` during normalization, preserving the SQL text verbatim.

#### Scenario: Custom SQL is preserved during normalization
- **WHEN** a `DatasourceInventory` has `custom_sql="SELECT id, name FROM users"`
- **THEN** the resulting `NormalizedDatasource` has `custom_sql="SELECT id, name FROM users"`

#### Scenario: Null custom SQL is preserved during normalization
- **WHEN** a `DatasourceInventory` has `custom_sql=None`
- **THEN** the resulting `NormalizedDatasource` has `custom_sql=None`

### Requirement: Custom SQL datasource renders as derived_table

The system SHALL render a LookML `derived_table: { sql: ... ;; }` block instead of `sql_table_name:` when a `NormalizedDatasource` has a non-null `custom_sql` value.

#### Scenario: Custom SQL datasource emits derived_table block
- **WHEN** a `NormalizedDatasource` has `custom_sql="SELECT * FROM orders WHERE active = 1"`
- **THEN** the rendered LookML view contains `derived_table: {` with `sql: SELECT * FROM orders WHERE active = 1 ;;` and does NOT contain `sql_table_name:`

#### Scenario: Regular datasource still emits sql_table_name
- **WHEN** a `NormalizedDatasource` has `custom_sql=None` and `table_name="ORDERS"`
- **THEN** the rendered LookML view contains `sql_table_name:` and does NOT contain `derived_table:`

#### Scenario: Fields in custom SQL view reference TABLE correctly
- **WHEN** a `NormalizedDatasource` has `custom_sql` set and contains dimension fields
- **THEN** the dimension `sql:` clauses still use `${TABLE}.field_name` references (same as regular views)
