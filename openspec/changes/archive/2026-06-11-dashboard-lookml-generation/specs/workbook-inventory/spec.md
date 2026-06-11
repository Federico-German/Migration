## MODIFIED Requirements

### Requirement: Extract a normalized inventory of workbook contents

The system SHALL extract an inventory of Tableau workbook contents that includes, where available: workbook name, dashboards, worksheets, data sources, connections, tables, joins and relationships, fields, calculated fields, parameters, filters, field usage by worksheet, and worksheet usage by dashboard.

The workbook name SHALL be derived using the following priority:
1. The `caption` attribute of the `<workbook>` XML element, if present.
2. The filename stem (without extension) of the `.twb` file path carried by `TableauDocument.source_path`.

The workbook name SHALL NOT be derived from the `source-build` attribute, which contains the Tableau application version string.

Each worksheet in the inventory SHALL include a `mark_type` field extracted from the `class` attribute of the first `<mark>` element found within the worksheet's XML subtree. When no `<mark>` element exists or the `class` attribute is absent, `mark_type` SHALL be `None`.

#### Scenario: Dashboards are listed
- **WHEN** a workbook containing one or more dashboards is processed
- **THEN** every dashboard appears in the inventory with its name and a stable reference

#### Scenario: Worksheets are listed
- **WHEN** a workbook containing one or more worksheets is processed
- **THEN** every worksheet appears in the inventory with its name and parent workbook reference

#### Scenario: Worksheet field usage tracks per-datasource provenance
- **WHEN** a worksheet has multiple `<datasource-dependencies>` elements referencing different datasources
- **THEN** the inventory records which fields belong to which datasource, preserving the per-dependency association rather than mixing all fields into one flat list

#### Scenario: Fields from different datasource dependencies are not conflated
- **WHEN** a worksheet references fields from both `Attrition data` and `Parameters` datasources
- **THEN** the `Attrition data` fields are attributed to `Attrition data` and the `Parameters` fields are attributed to `Parameters`

#### Scenario: Worksheet mark type is extracted from mark element
- **WHEN** a worksheet contains `<mark class="Bar">` in its XML subtree
- **THEN** the `WorksheetInventory.mark_type` is `"Bar"`

#### Scenario: Pie mark type is extracted
- **WHEN** a worksheet contains `<mark class="Pie">`
- **THEN** the `WorksheetInventory.mark_type` is `"Pie"`

#### Scenario: Automatic mark type is extracted
- **WHEN** a worksheet contains `<mark class="Automatic">`
- **THEN** the `WorksheetInventory.mark_type` is `"Automatic"`

#### Scenario: Missing mark element produces None
- **WHEN** a worksheet has no `<mark>` element in its XML subtree
- **THEN** the `WorksheetInventory.mark_type` is `None`

#### Scenario: Mark element without class attribute produces None
- **WHEN** a worksheet has a `<mark>` element with no `class` attribute
- **THEN** the `WorksheetInventory.mark_type` is `None`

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

The zone-matching logic SHALL handle both Tableau zone formats:
1. **Legacy format**: `<zone type="worksheet" name="..." />` — matched by `type == "worksheet"`.
2. **Modern format** (Tableau Desktop 2020+): `<zone name="..." />` with no `type` or `type-v2` attribute — matched by `name` existing in the known worksheet set AND `type-v2` being absent.

Zones with a `type-v2` attribute (e.g. `filter`, `text`, `title`, `color`, `layout-basic`, `layout-flow`) SHALL NOT be treated as worksheet references, even if their `name` matches a known worksheet.

#### Scenario: Dashboard worksheets extracted from modern TWB format
- **WHEN** a dashboard contains `<zone>` elements using the modern `type-v2` convention (no `type="worksheet"` attribute)
- **THEN** zones with a `name` matching a known worksheet and no `type-v2` attribute are recorded as worksheet references

#### Scenario: Filter zones with worksheet names are excluded
- **WHEN** a dashboard contains a `<zone name="SomeSheet" type-v2="filter" ...>` element where `SomeSheet` is a known worksheet
- **THEN** that zone is NOT recorded as a worksheet reference

#### Scenario: Legacy format still works
- **WHEN** a dashboard contains `<zone type="worksheet" name="SomeSheet" />` elements
- **THEN** those zones are still correctly recorded as worksheet references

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

#### Scenario: Workbook name derived from filename
- **WHEN** a `.twb` file named `complex_superstore.twb` is processed and the `<workbook>` element has no `caption` attribute
- **THEN** `workbook_name` in the inventory is `"complex_superstore"`

#### Scenario: Workbook name derived from caption attribute
- **WHEN** the `<workbook>` element has `caption="My Custom Name"`
- **THEN** `workbook_name` in the inventory is `"My Custom Name"`

#### Scenario: Workbook name never uses source-build
- **WHEN** the `<workbook>` element has `source-build="2023.1.0"` and no `caption` attribute and the file is named `sales_report.twb`
- **THEN** `workbook_name` is `"sales_report"`, not `"2023.1.0"`

### Requirement: Backfill datasource fields from worksheet usage respects datasource boundaries

The system SHALL backfill missing datasource fields from worksheet usage data. When a worksheet references fields across multiple datasources, the backfill SHALL add each field ONLY to the datasource it was declared under in the worksheet's `<datasource-dependencies>`, not to whichever datasource appears first.

#### Scenario: Backfill adds fields to correct datasource
- **WHEN** a worksheet references `[Age]` under `<datasource-dependencies datasource="Attrition data">` and `[Age (bin) Parameter]` under `<datasource-dependencies datasource="Parameters">`
- **THEN** `[Age]` is backfilled only to `Attrition data` and `[Age (bin) Parameter]` is backfilled only to `Parameters`

#### Scenario: Backfill does not cross-contaminate datasources
- **WHEN** a worksheet has dependencies on two datasources and the Parameters datasource contains only one parameter field
- **THEN** the Parameters datasource does NOT receive any fields from the other datasource after backfill

#### Scenario: Backfill still adds missing fields
- **WHEN** a datasource has a live connection and worksheets reference fields not declared as `<column>` elements in the datasource
- **THEN** those fields are added to the correct datasource's field list with a warning

#### Scenario: Existing behavior for single-datasource worksheets is preserved
- **WHEN** a worksheet references only one datasource
- **THEN** backfill behavior is identical to the current implementation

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
