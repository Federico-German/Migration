## ADDED Requirements

### Requirement: Split joined datasource into per-table NormalizedDatasource objects

The system SHALL split a `DatasourceInventory` that has non-empty `joins` into multiple `NormalizedDatasource` objects during normalization — one per physical table referenced in the join tree. Each split datasource SHALL have its own stable ID, normalized name (from the Tableau table alias), `table_name`, and `source_table` label.

#### Scenario: Datasource with two joined tables produces two NormalizedDatasource objects
- **WHEN** a `DatasourceInventory` has joins referencing tables "Opportunity" and "Account"
- **THEN** normalization produces two `NormalizedDatasource` objects with names `opportunity` and `account`

#### Scenario: Datasource with no joins produces one NormalizedDatasource (unchanged)
- **WHEN** a `DatasourceInventory` has empty `joins`
- **THEN** normalization produces exactly one `NormalizedDatasource` as before

#### Scenario: Primary table is the join-tree root
- **WHEN** a join tree has "Opportunities" as the deepest left-most table
- **THEN** the first `NormalizedDatasource` in the output corresponds to "Opportunities"

#### Scenario: Salesforce fixture produces 7 NormalizedDatasource objects
- **WHEN** the `salesforce_open_pipeline.twbx` fixture is normalized
- **THEN** the primary datasource is split into 7 `NormalizedDatasource` objects (Opportunities, Owned By, Account, Manager, OpportunityLineItem, OpportunityHistory, OpportunityStage)

### Requirement: Assign fields to owning table using three-tier resolution

The system SHALL assign each field to its owning physical table using a three-tier priority:
1. `cols_map` — display name maps to `[Table].[Field]`
2. `metadata-records` parent — `parent-name` attribute (if extracted)
3. Bracket-qualified column name — `[Table].[Field]` pattern in the original name

Fields that cannot be resolved to any table SHALL be assigned to the primary table (join-tree root) with a warning.

#### Scenario: Field resolved via cols_map
- **WHEN** a field has display name "Account Fax" and `cols_map` maps it to table "Account"
- **THEN** the field is assigned to the `account` NormalizedDatasource

#### Scenario: Field resolved via bracket-qualified name
- **WHEN** a field has name `[Opportunity].[StageName]` and no cols_map entry
- **THEN** the field is assigned to the `opportunity` NormalizedDatasource with the table prefix stripped (field name becomes `stage_name`)

#### Scenario: Unresolvable field falls back to primary table with warning
- **WHEN** a field cannot be matched to any table via any of the three tiers
- **THEN** the field is assigned to the primary table's NormalizedDatasource and a warning is emitted

#### Scenario: Table prefix is stripped from field name
- **WHEN** a field is assigned to a table via bracket matching (e.g., `[Account].[Fax]`)
- **THEN** the normalized field name is derived from the field portion only (`fax`), not the full qualified name

### Requirement: Produce deterministic join relationships at normalization

The system SHALL produce `NormalizedJoinRelationship` objects from the extracted `JoinInventory` list and include them on the `NormalizedSemanticLayer`. Each relationship SHALL carry `left_view`, `right_view`, `join_type`, `relationship` (LookML cardinality), and `sql_on`.

#### Scenario: Join ON clause is transformed to LookML syntax
- **WHEN** an ON clause is `[Opportunities].[AccountId] = [Account].[Id]`
- **THEN** the `sql_on` is `${opportunities.account_id} = ${account.id}` (using normalized view and field names)

#### Scenario: Join type maps to LookML cardinality
- **WHEN** join_type is `"left"`
- **THEN** `relationship` is `"many_to_one"`

#### Scenario: Cross join maps to many_to_many
- **WHEN** join_type is `"cross"`
- **THEN** `relationship` is `"many_to_many"`

#### Scenario: Relationships reference normalized view names
- **WHEN** tables "Opportunities" and "Owned By" are joined
- **THEN** `left_view` is `opportunities` and `right_view` is `owned_by`

### Requirement: Duplicate table alias names are resolved

The system SHALL handle duplicate table aliases (e.g., two joins to the same physical table with different aliases) by using `resolve_collisions()` on the table alias names.

#### Scenario: Two tables with same alias get deduplicated names
- **WHEN** a join tree references two tables both aliased as "User" (e.g., "Owned By" uses `[User]` and "Manager" uses `[User]`)
- **THEN** the Tableau-assigned alias names ("Owned By", "Manager") are used as view names, not the physical table name

### Requirement: Splitting is LLM-free and deterministic

The system SHALL NOT call any LLM during splitting. Identical input SHALL produce identical split output.

#### Scenario: No LLM calls during splitting
- **WHEN** a multi-table datasource is split
- **THEN** no LLM provider or LangChain model is instantiated or called

#### Scenario: Identical input produces identical split
- **WHEN** the same multi-table datasource is split twice
- **THEN** the resulting NormalizedDatasource objects, field assignments, and relationships are identical
