## ADDED Requirements

### Requirement: Extract join tree from datasource XML

The system SHALL extract `<relation type='join'>` elements from the `<connection>` subtree of a Tableau datasource and flatten the recursive join tree into a list of `JoinInventory` objects, each carrying `left_table`, `right_table`, `join_type`, and `on_clause`.

#### Scenario: Flat join with two direct table children
- **WHEN** a datasource contains a `<relation type='join'>` with two direct `<relation type='table'>` children (e.g., Opportunity and Account)
- **THEN** the extractor produces one `JoinInventory` with `left_table` and `right_table` matching the table names, `join_type` from the `join` attribute, and `on_clause` from the `<clause>` child's expression text

#### Scenario: Nested join tree is flattened
- **WHEN** a datasource contains nested `<relation type='join'>` elements (left child is another join, right child is a table)
- **THEN** the extractor produces one `JoinInventory` per join node, with `left_table` derived by recursing to the deepest left-most `<relation type='table'>` leaf and `right_table` from the direct table child

#### Scenario: ON clause is extracted from expression ops
- **WHEN** a join clause contains `<expression op='[Opportunities].[OwnerId]' />` and `<expression op='[Owned By].[Id]' />`
- **THEN** the `on_clause` is `[Opportunities].[OwnerId] = [Owned By].[Id]`

#### Scenario: Datasource with no joins produces empty list
- **WHEN** a datasource has a `<connection>` with only `<relation type='table'>` (no join relations)
- **THEN** the `joins` list on `DatasourceInventory` is empty

#### Scenario: Join type defaults to inner when absent
- **WHEN** a `<relation type='join'>` has no `join` attribute
- **THEN** the `JoinInventory.join_type` defaults to `"inner"`

#### Scenario: Salesforce fixture produces expected joins
- **WHEN** the `salesforce_open_pipeline.twbx` fixture is extracted
- **THEN** the primary datasource has 7 or more `JoinInventory` entries covering all physical table pairs (Opportunities, Owned By, Account, Manager, OpportunityLineItem, OpportunityHistory, OpportunityStage)

### Requirement: Extract column-to-table ownership map

The system SHALL extract the `<cols>` element from a Tableau datasource, producing a `cols_map` dict that maps display column names (bracket-stripped keys) to `[Table].[PhysicalField]` values.

#### Scenario: Cols map entry is extracted
- **WHEN** a datasource contains `<cols><map key='[Account Fax]' value='[Account].[Fax]' /></cols>`
- **THEN** `cols_map` contains `{"Account Fax": "Account"}` (key stripped of brackets, value is the table name)

#### Scenario: Datasource with no cols element produces empty map
- **WHEN** a datasource has no `<cols>` element
- **THEN** `cols_map` is an empty dict

#### Scenario: Salesforce fixture produces non-empty cols map
- **WHEN** the `salesforce_open_pipeline.twbx` fixture is extracted
- **THEN** the primary datasource has a `cols_map` with entries mapping display names to table names (e.g., `"Account Fax"` → `"Account"`, `"About Me"` → `"Owned By"`)

### Requirement: JoinInventory and cols_map on DatasourceInventory model

The system SHALL add `joins: List[JoinInventory]` and `cols_map: Dict[str, str]` fields to `DatasourceInventory`. Both SHALL default to empty (list and dict respectively) to maintain backward compatibility.

#### Scenario: JoinInventory model has required fields
- **WHEN** a `JoinInventory` is constructed
- **THEN** it has `left_table: str`, `right_table: str`, `join_type: str`, and `on_clause: str`

#### Scenario: DatasourceInventory with no joins round-trips unchanged
- **WHEN** a `DatasourceInventory` with empty `joins` and `cols_map` is serialized via `model_dump()` and reconstructed via `model_validate()`
- **THEN** the result is identical to the original

#### Scenario: Extraction is LLM-free
- **WHEN** join extraction and cols map extraction run
- **THEN** no LLM provider or LangChain model is instantiated or called
