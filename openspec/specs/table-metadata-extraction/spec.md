## ADDED Requirements

### Requirement: Extract table metadata from relation elements
The system SHALL extract `db_schema` and `table_name` from `<relation type="table">` elements nested under `<connection>` in Tableau datasource XML, stripping bracket notation and splitting on `.`.

#### Scenario: Relation element with schema and table
- **WHEN** a datasource contains `<relation name='ORDERS' table='[PUBLIC].[ORDERS]' type='table' />`
- **THEN** the extracted inventory has `db_schema="PUBLIC"` and `table_name="ORDERS"`

#### Scenario: Relation element with table only (no schema)
- **WHEN** a datasource contains `<relation name='ORDERS' table='ORDERS' type='table' />`
- **THEN** the extracted inventory has `db_schema=None` and `table_name="ORDERS"`

#### Scenario: No relation element present
- **WHEN** a datasource has a `<connection>` with no `<relation>` child (e.g., CSV-based)
- **THEN** the extracted inventory has `db_schema=None` and `table_name=None` and a warning is NOT emitted (this is expected for file-based sources)

#### Scenario: Custom SQL relation is skipped
- **WHEN** a datasource contains only `<relation type="text">` (custom SQL) and no `<relation type="table">`
- **THEN** the extracted inventory has `db_schema=None` and `table_name=None` and a warning is emitted noting custom SQL datasource

#### Scenario: Multiple relation elements uses first table type
- **WHEN** a datasource contains multiple `<relation>` elements including one with `type="table"`
- **THEN** the extractor uses the first `<relation type="table">` for schema/table extraction

### Requirement: Propagate table metadata through normalization
The system SHALL carry `db_schema` and `table_name` from `DatasourceInventory` through to `NormalizedDatasource` without modification.

#### Scenario: Schema and table_name pass through normalization
- **WHEN** a `DatasourceInventory` has `db_schema="PUBLIC"` and `table_name="ORDERS"`
- **THEN** the resulting `NormalizedDatasource` has `db_schema="PUBLIC"` and `table_name="ORDERS"`

#### Scenario: None values pass through normalization
- **WHEN** a `DatasourceInventory` has `db_schema=None` and `table_name=None`
- **THEN** the resulting `NormalizedDatasource` has `db_schema=None` and `table_name=None`

### Requirement: Build qualified sql_table_name in LookML
The system SHALL construct `sql_table_name` from schema and table_name metadata when available, falling back gracefully.

#### Scenario: Schema and table produce qualified name
- **WHEN** a `NormalizedDatasource` has `db_schema="PUBLIC"` and `table_name="ORDERS"`
- **THEN** the rendered LookML contains `sql_table_name: PUBLIC.ORDERS ;;`

#### Scenario: Table only produces unqualified name
- **WHEN** a `NormalizedDatasource` has `db_schema=None` and `table_name="ORDERS"`
- **THEN** the rendered LookML contains `sql_table_name: ORDERS ;;`

#### Scenario: No table metadata falls back to datasource name
- **WHEN** a `NormalizedDatasource` has `db_schema=None` and `table_name=None`
- **THEN** the rendered LookML contains `sql_table_name: <datasource_name> ;;` using the normalized datasource name
