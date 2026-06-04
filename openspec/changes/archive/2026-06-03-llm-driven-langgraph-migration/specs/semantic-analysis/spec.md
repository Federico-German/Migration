## ADDED Requirements

### Requirement: LLM-driven semantic analysis
The analyze phase SHALL use the LLM to produce an enriched semantic model from the raw inventory. This replaces mechanical normalization (`normalize_inventory`), structural graph construction (`build_graph`), rule-based classification (`classify_field`), and regex-based formula translation (`translate_formula`).

#### Scenario: Enriched semantic model produced from raw inventory
- **WHEN** the analyze phase receives a raw inventory (from `.twb` parsing or MCP metadata)
- **THEN** it produces an enriched semantic model containing views, fields, classifications, relationships, and risk assessments

### Requirement: Business-intent naming
The LLM SHALL assign business-intent names to views and fields based on semantic understanding of the workbook content, not mechanical snake_case conversion of Tableau XML names.

#### Scenario: Datasource gets a meaningful view name
- **WHEN** a datasource is named `federated.0hywbc10oyxf4y13ql3jg1fhfnxm` with fields like Order ID, Sales, Profit, Quantity
- **THEN** the LLM names the view something like `order_details` or `orders` with reasoning explaining the choice

#### Scenario: Calculated field gets a descriptive name
- **WHEN** a calculated field is named `[Calculation_123]` with formula `SUM([Profit]) / SUM([Sales])`
- **THEN** the LLM names it something like `profit_margin` with reasoning explaining the business intent

#### Scenario: Original names preserved
- **WHEN** the LLM assigns a business-intent name
- **THEN** the original Tableau name is preserved in the semantic model alongside the new name

### Requirement: Field classification with reasoning
The LLM SHALL classify each field into migration categories (dimension, measure, date_dimension_group, calculated_dimension, calculated_measure, parameter, filter, unsupported, needs_human_review) and provide a reasoning chain for each classification.

#### Scenario: Classification includes reasoning chain
- **WHEN** a field is classified as `calculated_measure`
- **THEN** the classification includes an ordered list of reasoning steps explaining why

#### Scenario: Classification includes alternatives considered
- **WHEN** a field is classified
- **THEN** the classification includes alternatives that were considered and why they were rejected

#### Scenario: Classification includes confidence score
- **WHEN** a field is classified
- **THEN** a confidence score between 0.0 and 1.0 is assigned based on the LLM's assessment

### Requirement: Relationship inference
The LLM SHALL infer relationships between datasources and fields that are not explicit in the XML, such as shared entities, implicit join keys, and duplicate fields across views.

#### Scenario: Shared entity detected across datasources
- **WHEN** two datasources contain fields with matching names and types (e.g., both have `Order ID`)
- **THEN** the LLM identifies a potential shared-entity relationship with a suggested join key and reasoning

#### Scenario: Explicit MCP relationships used when available
- **WHEN** Tableau MCP metadata includes `logicalTableRelationships` with explicit join keys
- **THEN** the LLM uses these directly instead of inferring, with higher confidence

#### Scenario: No false relationships inferred
- **WHEN** datasources have no apparent relationship
- **THEN** the LLM does not fabricate a relationship; it reports no relationship found

### Requirement: Risk assessment
The LLM SHALL assess migration risk for each field and datasource, identifying unsupported patterns, table calculations, LOD expressions, and other constructs that cannot be safely migrated.

#### Scenario: Table calculation flagged as unsupported
- **WHEN** a calculated field uses `RUNNING_TOTAL`, `WINDOW_SUM`, or other table calculation functions
- **THEN** it is classified as unsupported with risk level "high" and reasoning explaining the dependency on viz-level context

#### Scenario: LOD expression flagged as high-risk
- **WHEN** a calculated field uses `{FIXED ...}`, `{INCLUDE ...}`, or `{EXCLUDE ...}`
- **THEN** it is classified as high-risk with reasoning explaining the migration challenge and suggesting derived table as an approach

#### Scenario: Simple formula classified as low-risk
- **WHEN** a calculated field uses `SUM([Sales])` or `[Field_A] + [Field_B]`
- **THEN** it is classified as low-risk with reasoning confirming the formula uses standard SQL-translatable constructs
