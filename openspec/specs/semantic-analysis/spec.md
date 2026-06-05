## ADDED Requirements

### Requirement: LLM-driven semantic analysis
The analyze phase SHALL run the deterministic baseline builder first to produce a valid `EnrichedSemanticModel` from the raw inventory, then use the LLM to enrich it via a ReAct loop, then run a parallel batched description enrichment pass to fill undescribed fields. The LLM enriches — it does not replace — the deterministic classification, normalization, and formula translation. If the LLM fails or produces an invalid model, the deterministic baseline SHALL be used as-is.

#### Scenario: Enriched semantic model produced from raw inventory
- **WHEN** the analyze phase receives a raw inventory (from `.twb` parsing or MCP metadata)
- **THEN** it first builds a deterministic baseline model, then runs the LLM ReAct loop to enrich it, then runs the description enrichment pass, and produces an enriched semantic model containing views, fields, classifications, relationships, descriptions, and risk assessments

#### Scenario: Deterministic baseline always produces views
- **WHEN** the raw inventory contains at least one datasource with fields
- **THEN** the deterministic baseline produces at least one view with all fields classified, regardless of LLM availability

#### Scenario: LLM enrichment starts from baseline
- **WHEN** the ReAct loop runs for a datasource
- **THEN** the closure store is seeded with the deterministic baseline so the LLM can read and enrich it via `read_semantic_model` and `update_semantic_model`

#### Scenario: Description enrichment runs after ReAct loop
- **WHEN** the ReAct loop completes for a datasource
- **THEN** the system runs the description enrichment pass on undescribed fields before schema validation

#### Scenario: LLM failure falls back to baseline
- **WHEN** the LLM enrichment fails (ReAct loop produces an invalid model, Pydantic validation fails, or LLM is unavailable)
- **THEN** the deterministic baseline is used as the semantic model for that datasource and a reasoning record is logged explaining the fallback

#### Scenario: Structured output fallback removed
- **WHEN** the store model (from the ReAct loop) fails validation
- **THEN** the system falls back to the deterministic baseline directly, without making an additional `llm.with_structured_output()` call

#### Scenario: Exceptions are logged not swallowed
- **WHEN** Pydantic validation or LLM calls raise exceptions during the analyze phase
- **THEN** the exception details are emitted via the run logger before falling back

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

#### Scenario: Baseline names used when LLM fails
- **WHEN** the LLM fails to provide business-intent names
- **THEN** the deterministic snake_case names from `normalize_identifier()` are used

### Requirement: Field classification with reasoning
The LLM SHALL review and potentially improve field classifications from the deterministic baseline, providing reasoning chains for any reclassifications.

#### Scenario: High-confidence baseline classifications preserved
- **WHEN** the deterministic baseline classified a field with confidence ≥ 0.85
- **THEN** the LLM SHALL NOT downgrade the classification unless it provides explicit reasoning with higher confidence

#### Scenario: Ambiguous fields enriched by LLM
- **WHEN** the deterministic baseline classified a field as `needs_human_review` with confidence 0.0
- **THEN** the LLM MAY reclassify it with a reasoning chain and confidence score

#### Scenario: Classification includes reasoning chain
- **WHEN** a field is classified as `calculated_measure`
- **THEN** the classification includes an ordered list of reasoning steps explaining why

#### Scenario: Classification includes alternatives considered
- **WHEN** a field is classified
- **THEN** the classification includes alternatives that were considered and why they were rejected

#### Scenario: Classification includes confidence score
- **WHEN** a field is classified
- **THEN** a confidence score between 0.0 and 1.0 is assigned based on the LLM's assessment

### Requirement: Semantic graph cross-datasource parameter edges
The semantic graph builder SHALL emit a `calculated_field_depends_on_parameter` edge for every calculated field that references a Tableau parameter by its internal bracket name (e.g. `[Parameter 1]`). `NormalizedField.original_tableau_name` MUST be set for all `is_parameter=True` fields; this value is the authoritative key used to resolve cross-datasource parameter references in the graph index.

#### Scenario: Cross-datasource parameter ref resolved via internal name
- **WHEN** a calculated field in datasource A has `referenced_fields=["[Sales]", "[Parameter 1]"]` and the Parameters datasource contains a field with `original_tableau_name="[Parameter 1]"`
- **THEN** `build_graph()` emits both `above_sales_threshold → sales (calculated_field_depends_on_field)` and `above_sales_threshold → parameter_1 (calculated_field_depends_on_parameter)`

#### Scenario: Warning emitted when original_tableau_name is absent
- **WHEN** a parameter field has `original_tableau_name=None` and a calculated field references it by its Tableau internal name (e.g. `[Parameter 1]`)
- **THEN** `build_graph()` emits a WARNING log stating that the ref cannot be resolved and that `original_tableau_name` must be set, and the edge is silently omitted rather than raising an exception

#### Scenario: original_tableau_name enforced at normalisation
- **WHEN** `normalize_inventory()` processes a datasource containing a parameter column
- **THEN** the resulting `NormalizedField` always has `original_tableau_name` set to the raw Tableau bracket name from the XML (e.g. `"[Parameter 1]"`)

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
