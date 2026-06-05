## ADDED Requirements

### Requirement: Extract a normalized inventory of workbook contents

The system SHALL extract an inventory of Tableau workbook contents that includes, where available: workbook name, dashboards, worksheets, data sources, connections, tables, joins and relationships, fields, calculated fields, parameters, filters, field usage by worksheet, and worksheet usage by dashboard.

#### Scenario: Dashboards are listed
- **WHEN** a workbook containing one or more dashboards is processed
- **THEN** every dashboard appears in the inventory with its name and a stable reference

#### Scenario: Worksheets are listed
- **WHEN** a workbook containing one or more worksheets is processed
- **THEN** every worksheet appears in the inventory with its name and parent workbook reference

#### Scenario: Data sources are listed
- **WHEN** a workbook containing one or more data sources is processed
- **THEN** every data source appears in the inventory with name, connection details (redaction not yet applied at this stage), referenced tables, and when available: `db_schema` and `table_name` extracted from `<relation type="table">` elements

#### Scenario: Calculated field formulas and dependencies are extracted
- **WHEN** the workbook contains calculated fields
- **THEN** each calculated field's formula text and referenced source fields are recorded in the inventory

#### Scenario: Field-to-worksheet usage is recorded
- **WHEN** worksheets reference fields
- **THEN** the inventory records, for every worksheet, the list of fields it uses

#### Scenario: Worksheet-to-dashboard usage is recorded
- **WHEN** dashboards reference worksheets
- **THEN** the inventory records, for every dashboard, the list of worksheets it contains

#### Scenario: Aggregation attribute is extracted
- **WHEN** a `<column>` element has an `aggregation` attribute (e.g. `aggregation="Sum"`)
- **THEN** the corresponding `FieldRef` or `CalculatedFieldInventory` record has `aggregation` set to that value

#### Scenario: Missing aggregation attribute defaults to None
- **WHEN** a `<column>` element has no `aggregation` attribute
- **THEN** the corresponding record has `aggregation` set to `None`

#### Scenario: Parameters are extracted from the Parameters datasource
- **WHEN** the workbook contains a datasource with `<column>` elements that have a `param-domain-type` attribute
- **THEN** each such column is extracted as a `ParameterInventory` (not as a `FieldRef` or `CalculatedFieldInventory`) and added to `DatasourceInventory.parameters`

#### Scenario: Parameters do not appear in fields or calculated_fields lists
- **WHEN** a `<column>` element has a `param-domain-type` attribute
- **THEN** it does not appear in `DatasourceInventory.fields` or `DatasourceInventory.calculated_fields`

### Requirement: Tolerate missing optional metadata

The system SHALL continue inventory extraction when optional Tableau metadata is missing and SHALL record structured warnings rather than failing the run.

#### Scenario: Missing optional metadata produces warnings
- **WHEN** a workbook is missing optional fields such as worksheet captions, dashboard layout details, or data-source friendly names
- **THEN** the inventory is still produced and a warning is recorded for each missing optional field category

### Requirement: Inventory extraction is deterministic and LLM-free

The system SHALL produce identical inventory output for identical input and SHALL NOT call OpenAI during inventory extraction.

#### Scenario: Identical input produces identical inventory
- **WHEN** the same parsed workbook is processed twice
- **THEN** the resulting inventory objects are structurally equal

#### Scenario: No LLM calls during inventory extraction
- **WHEN** the inventory extraction stage runs
- **THEN** no OpenAI provider method is invoked
