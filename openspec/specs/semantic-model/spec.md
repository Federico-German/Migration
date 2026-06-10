## ADDED Requirements

### Requirement: NormalizedDatasource carries source table identity

The system SHALL add an optional `source_table: Optional[str]` field to `NormalizedDatasource` indicating the physical table this view represents when the datasource was split from a multi-table join. Single-table datasources SHALL have `source_table=None`.

#### Scenario: Split datasource has source_table set
- **WHEN** a joined datasource is split into per-table NormalizedDatasource objects
- **THEN** each split datasource has `source_table` set to the Tableau table alias (e.g., "Opportunities", "Account")

#### Scenario: Single-table datasource has source_table None
- **WHEN** a datasource has no joins
- **THEN** `source_table` is `None`

### Requirement: NormalizedSemanticLayer carries join relationships

The system SHALL add a `join_relationships: List[NormalizedJoinRelationship]` field to `NormalizedSemanticLayer`, defaulting to an empty list. `NormalizedJoinRelationship` SHALL carry `left_view: str`, `right_view: str`, `join_type: str`, `relationship: str`, and `sql_on: str`.

#### Scenario: Join relationships are populated for multi-table datasource
- **WHEN** a workbook with a multi-table datasource is normalized
- **THEN** `NormalizedSemanticLayer.join_relationships` contains one entry per join, with `left_view` and `right_view` referencing normalized datasource names

#### Scenario: Single-table workbook has empty join_relationships
- **WHEN** a workbook with only single-table datasources is normalized
- **THEN** `NormalizedSemanticLayer.join_relationships` is an empty list

#### Scenario: New fields are backward compatible
- **WHEN** existing code accesses a `NormalizedSemanticLayer` produced from a single-table workbook
- **THEN** behavior is identical to before (new fields default to None/empty list)

## MODIFIED Requirements

### Requirement: Normalize Tableau metadata into an intermediate representation

The system SHALL convert raw Tableau metadata into a normalized intermediate representation that includes stable IDs and normalized identifiers for workbook, dashboard, worksheet, data source, table, field, calculated field, parameter, filter, relationship or join, migration decision, and warning objects. When a datasource has join metadata, the system SHALL split it into multiple data source objects (one per physical table) with fields assigned to their owning table.

#### Scenario: Every object receives a stable internal ID
- **WHEN** normalization runs over an inventory
- **THEN** every normalized object has a stable internal ID with a human-readable type prefix (e.g., `workbook_`, `dashboard_`, `field_`)

#### Scenario: Display names are normalized to valid identifiers
- **WHEN** an original Tableau display name contains spaces, mixed case, or special characters
- **THEN** the normalized identifier is `snake_case`, ASCII-only, and matches `[a-z][a-z0-9_]*`

#### Scenario: Original names are preserved
- **WHEN** an object is normalized
- **THEN** the original Tableau display name is retained on a `label` field alongside the normalized identifier

#### Scenario: Joined datasource produces multiple NormalizedDatasource objects
- **WHEN** a `DatasourceInventory` has non-empty `joins`
- **THEN** normalization produces one `NormalizedDatasource` per physical table, each with its own stable ID, name, and field subset

#### Scenario: Single-table datasource produces one NormalizedDatasource (unchanged)
- **WHEN** a `DatasourceInventory` has empty `joins`
- **THEN** normalization produces exactly one `NormalizedDatasource` as before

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
