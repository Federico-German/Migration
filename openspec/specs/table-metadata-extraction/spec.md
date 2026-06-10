## MODIFIED Requirements

### Requirement: Extract table metadata from relation elements
The system SHALL extract `db_schema` and `table_name` from `<relation type="table">` elements nested under `<connection>` in Tableau datasource XML, stripping bracket notation and splitting on `.`. When a datasource has `<relation type='join'>` elements, the system SHALL extract metadata from all `<relation type='table'>` leaves in the join tree, not just the first one.

#### Scenario: Relation element with schema and table
- **WHEN** a datasource contains `<relation name='ORDERS' table='[PUBLIC].[ORDERS]' type='table' />`
- **THEN** the extracted inventory has `db_schema="PUBLIC"` and `table_name="ORDERS"`

#### Scenario: Relation element with table only (no schema)
- **WHEN** a datasource contains `<relation name='ORDERS' table='ORDERS' type='table' />`
- **THEN** the extracted inventory has `db_schema=None` and `table_name="ORDERS"`

#### Scenario: No relation element present
- **WHEN** a datasource has a `<connection>` with no `<relation>` child (e.g., CSV-based)
- **THEN** the extracted inventory has `db_schema=None` and `table_name=None` and a warning is NOT emitted (this is expected for file-based sources)

#### Scenario: Custom SQL relation extracts SQL text and emits warning
- **WHEN** a datasource contains only `<relation type="text">SELECT * FROM orders WHERE active = 1</relation>` and no `<relation type="table">`
- **THEN** the extracted inventory has `db_schema=None`, `table_name=None`, `custom_sql="SELECT * FROM orders WHERE active = 1"`, and a warning is emitted noting custom SQL datasource

#### Scenario: Multiple relation elements uses first table type
- **WHEN** a datasource contains multiple `<relation>` elements including one with `type="table"`
- **THEN** the extractor uses the first `<relation type="table">` for schema/table extraction

#### Scenario: Join tree contains multiple table relations
- **WHEN** a datasource has `<relation type='join'>` elements containing `<relation type='table'>` leaves for tables Opportunity, Account, and User
- **THEN** the `table_name` on `DatasourceInventory` is set from the primary table (join-tree root), and per-table metadata is available via the `joins` list
