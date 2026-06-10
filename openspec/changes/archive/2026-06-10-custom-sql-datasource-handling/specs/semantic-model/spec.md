## ADDED Requirements

### Requirement: NormalizedDatasource carries custom SQL

The system SHALL add an optional `custom_sql: Optional[str]` field to `NormalizedDatasource`, defaulting to `None`. When the source `DatasourceInventory` has a non-null `custom_sql`, this value SHALL be carried through verbatim.

#### Scenario: Custom SQL datasource has custom_sql set
- **WHEN** a `DatasourceInventory` with `custom_sql="SELECT id FROM users"` is normalized
- **THEN** the resulting `NormalizedDatasource` has `custom_sql="SELECT id FROM users"`

#### Scenario: Regular datasource has custom_sql None
- **WHEN** a `DatasourceInventory` with `custom_sql=None` is normalized
- **THEN** the resulting `NormalizedDatasource` has `custom_sql=None`

#### Scenario: New field is backward compatible
- **WHEN** existing code constructs a `NormalizedDatasource` without passing `custom_sql`
- **THEN** `custom_sql` defaults to `None` and all existing behavior is unchanged
