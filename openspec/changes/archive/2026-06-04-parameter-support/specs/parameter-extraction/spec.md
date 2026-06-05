## ADDED Requirements

### Requirement: Detect Tableau parameters via param-domain-type attribute

The system SHALL identify `<column>` elements with a `param-domain-type` attribute as Tableau parameters and SHALL extract them into a `ParameterInventory` model distinct from regular fields and calculated fields.

#### Scenario: Range parameter detected
- **WHEN** a `<column>` element has `param-domain-type="range"` with a `<range>` child element
- **THEN** the extractor produces a `ParameterInventory` with `domain_type="range"`, `default_value` from the `<calculation formula="..."/>`, and `range_min`/`range_max` from the `<range>` element

#### Scenario: List parameter detected
- **WHEN** a `<column>` element has `param-domain-type="list"` with `<members>` children
- **THEN** the extractor produces a `ParameterInventory` with `domain_type="list"`, `default_value` from the `<calculation>`, and `allowed_values` as a list of `{alias, value}` dicts from `<member>` elements

#### Scenario: All-domain parameter detected
- **WHEN** a `<column>` element has `param-domain-type="all"`
- **THEN** the extractor produces a `ParameterInventory` with `domain_type="all"` and `default_value` from the `<calculation>`

#### Scenario: Regular column without param-domain-type is unchanged
- **WHEN** a `<column>` element has no `param-domain-type` attribute
- **THEN** it is processed as a regular field or calculated field (existing behavior)

### Requirement: ParameterInventory model captures parameter metadata

The system SHALL store parameter metadata in a `ParameterInventory` Pydantic model with fields: `name`, `caption`, `datatype`, `domain_type`, `default_value`, `range_min`, `range_max`, `allowed_values`.

#### Scenario: ParameterInventory is frozen and validates
- **WHEN** a `ParameterInventory` is constructed with valid fields
- **THEN** it is frozen (immutable) and all fields are accessible

#### Scenario: DatasourceInventory carries parameters
- **WHEN** a datasource contains parameter columns
- **THEN** `DatasourceInventory.parameters` contains one `ParameterInventory` per parameter, and those columns do not appear in `fields` or `calculated_fields`

### Requirement: Render LookML parameter blocks

The system SHALL render a `parameter:` block in LookML for each parameter, with correct `type`, `default_value`, and `allowed_value` blocks where applicable.

#### Scenario: Range integer parameter renders as number
- **WHEN** a parameter has `datatype="integer"` and `domain_type="range"` with `default_value="500"`
- **THEN** the rendered LookML contains `parameter: <name> { type: number  default_value: "500" }`

#### Scenario: List string parameter renders with allowed values
- **WHEN** a parameter has `datatype="string"`, `domain_type="list"`, and allowed values `[{alias: "East", value: "East"}, {alias: "West", value: "West"}]`
- **THEN** the rendered LookML contains `parameter: <name> { type: string  allowed_value: { label: "East"  value: "East" }  allowed_value: { label: "West"  value: "West" } }`

#### Scenario: Date parameter renders as date type
- **WHEN** a parameter has `datatype="date"` and `domain_type="range"`
- **THEN** the rendered LookML contains `parameter: <name> { type: date ... }`

#### Scenario: Parameter block appears before dimensions in view
- **WHEN** a view contains both parameters and regular fields
- **THEN** `parameter:` blocks are rendered after `sql_table_name` and before any `dimension:` or `measure:` blocks

### Requirement: Emit liquid parameter references in translated SQL

The system SHALL emit `{% parameter <name> %}` liquid syntax in SQL candidates when a formula references a known Tableau parameter, instead of converting the parameter reference to a bare column name.

#### Scenario: IF formula with parameter reference
- **WHEN** a formula is `IF [Sales] >= [Parameter 1] THEN "Above Threshold" ELSE "Below Threshold" END` and `[Parameter 1]` is a known parameter with normalized name `sales_threshold`
- **THEN** the SQL candidate is `CASE WHEN sales >= {% parameter sales_threshold %} THEN 'Above Threshold' ELSE 'Below Threshold' END`

#### Scenario: Arithmetic formula with parameter reference
- **WHEN** a formula is `[Sales] * [Parameter 1]` and `[Parameter 1]` is a known parameter with normalized name `discount_rate`
- **THEN** the SQL candidate is `sales * {% parameter discount_rate %}`

#### Scenario: Formula with no parameter references is unchanged
- **WHEN** a formula contains only regular field references and no known parameters
- **THEN** the translation behavior is identical to the current implementation

### Requirement: Protect liquid tags from LookML field-reference substitution

The system SHALL NOT convert identifiers inside `{% ... %}` liquid tags to `${field_name}` references during the `_tableau_refs_to_lookml()` post-processing step.

#### Scenario: Liquid tag preserved in SQL
- **WHEN** a SQL candidate contains `{% parameter sales_threshold %}`
- **THEN** `_tableau_refs_to_lookml()` outputs `{% parameter sales_threshold %}` unchanged, not `${%} ${parameter} ${sales_threshold} ${%}`

#### Scenario: Regular field refs still converted
- **WHEN** a SQL candidate contains both `sales` (regular field) and `{% parameter sales_threshold %}` (liquid tag)
- **THEN** `sales` becomes `${sales}` and the liquid tag is unchanged

### Requirement: Parameter extraction is deterministic and LLM-free

The system SHALL produce identical parameter extraction output for identical input and SHALL NOT call OpenAI during parameter extraction or rendering.

#### Scenario: Identical input produces identical parameters
- **WHEN** the same workbook with parameters is processed twice
- **THEN** the resulting `ParameterInventory` objects are structurally equal

#### Scenario: No LLM calls during parameter extraction
- **WHEN** parameter extraction or rendering runs
- **THEN** no OpenAI provider method is invoked
