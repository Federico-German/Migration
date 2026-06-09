## ADDED Requirements

### Requirement: Classify LOD expressions as `lod_expression` instead of `unsupported`

The system SHALL classify formulas containing `{FIXED ...}`, `{INCLUDE ...}`, or `{EXCLUDE ...}` as `lod_expression` with `confidence=0.0` and `human_review_recommended=True`, unless the formula contains a nested LOD.

#### Scenario: Simple FIXED LOD classified as lod_expression
- **GIVEN** a field with formula `{FIXED [Customer ID] : SUM([Sales])}`
- **WHEN** `classify_field()` is called
- **THEN** the result has `category="lod_expression"`, `confidence=0.0`, `human_review_recommended=True`

#### Scenario: INCLUDE LOD classified as lod_expression
- **GIVEN** a field with formula `{INCLUDE [Order ID] : SUM([Sales])}`
- **WHEN** `classify_field()` is called
- **THEN** the result has `category="lod_expression"`, `confidence=0.0`, `human_review_recommended=True`

#### Scenario: EXCLUDE LOD classified as lod_expression
- **GIVEN** a field with formula `{EXCLUDE [Category] : AVG([Discount])}`
- **WHEN** `classify_field()` is called
- **THEN** the result has `category="lod_expression"`, `confidence=0.0`, `human_review_recommended=True`

#### Scenario: Nested LOD stays unsupported
- **GIVEN** a field with formula `{FIXED [Category] : AVG({FIXED [Product] : SUM([Sales])})}`
- **WHEN** `classify_field()` is called
- **THEN** the result has `category="unsupported"`, `confidence=1.0`

#### Scenario: LOD embedded in larger formula classified as lod_expression
- **GIVEN** a field with formula `SUM([Sales]) / {FIXED [Region] : SUM([Sales])}`
- **WHEN** `classify_field()` is called
- **THEN** the result has `category="lod_expression"`, `confidence=0.0`, `human_review_recommended=True`

#### Scenario: Non-LOD formulas unchanged
- **GIVEN** a field with formula `SUM([Sales]) / SUM([Cost])`
- **WHEN** `classify_field()` is called
- **THEN** the result category is NOT `lod_expression` (existing behavior preserved)

### Requirement: Baseline maps lod_expression to derived_table lookml_type

The system SHALL map the `lod_expression` classification category to `lookml_type="derived_table"` with `needs_human_review=True` in the deterministic baseline **unless** the field matches the simple FIXED LOD parser, in which case it is reclassified as a dimension with `confidence=1.0` and `needs_human_review=False`.

#### Scenario: Simple FIXED LOD field in baseline is reclassified as dimension
- **GIVEN** a field classified as `lod_expression` with formula `{FIXED [Customer ID] : SUM([Sales])}`
- **WHEN** `build_deterministic_baseline()` processes the field
- **THEN** the output field has `lookml_type="dimension"`, `needs_human_review=False`, and `confidence=1.0`

#### Scenario: Non-matching LOD field in baseline has derived_table type
- **GIVEN** a field classified as `lod_expression` with an embedded LOD formula
- **WHEN** `build_deterministic_baseline()` processes the field
- **THEN** the output field has `lookml_type="derived_table"` and `needs_human_review=True`

#### Scenario: LOD field retains original formula in baseline
- **GIVEN** a field classified as `lod_expression` with formula `{FIXED [Customer ID] : SUM([Sales])}`
- **WHEN** `build_deterministic_baseline()` processes the field
- **THEN** the output field has `formula="{FIXED [Customer ID] : SUM([Sales])}"` preserved

### Requirement: Analyze prompt instructs LLM to handle LOD fields

The system SHALL include LOD-specific instructions in the analyze phase system prompt that direct the LLM to parse LOD formulas and create derived table views with explore joins.

#### Scenario: Analyze prompt contains LOD section
- **GIVEN** the analyze system prompt
- **WHEN** the prompt text is inspected
- **THEN** it contains instructions for handling `lookml_type="derived_table"` fields, including creating new views and relationships

### Requirement: LLM analyze phase creates derived table views for FIXED LODs

The system SHALL allow the LLM analyze phase to create new `ViewSchema` entries for derived tables and add `RelationshipSchema` entries for explore joins when processing FIXED LOD fields.

#### Scenario: FIXED LOD produces new view and relationship (llm)
- **GIVEN** a semantic model with a view "orders" containing a field with `lookml_type="derived_table"` and `formula="{FIXED [Customer ID] : SUM([Sales])}"`
- **WHEN** the analyze phase runs with LLM
- **THEN** the enriched semantic model contains a new view for the derived table with dimension fields and a relationship joining it to "orders"

#### Scenario: Original LOD field reclassified after analysis (llm)
- **GIVEN** a semantic model with a FIXED LOD field in view "orders"
- **WHEN** the analyze phase enriches the model
- **THEN** the original field's `lookml_type` is changed from `"derived_table"` to `"dimension"` and its `sql` references the new derived table view

### Requirement: Generate prompt instructs LLM to emit derived table blocks

The system SHALL include derived-table-specific instructions in the generate phase system prompt that direct the LLM to emit `derived_table:` blocks for views with no `sql_table_name`.

#### Scenario: Generate prompt contains derived table section
- **GIVEN** the generate system prompt
- **WHEN** the prompt text is inspected
- **THEN** it contains instructions for generating `derived_table: { sql: ... ;; }` blocks

### Requirement: LLM generate phase emits derived table LookML

The system SHALL allow the LLM generate phase to write LookML view files containing `derived_table:` blocks with SQL for LOD-sourced views.

#### Scenario: Derived table view file has derived_table block (llm)
- **GIVEN** a view in the semantic model with `sql_table_name=null` (derived table origin)
- **WHEN** the generate phase writes the LookML file
- **THEN** the output contains a `derived_table:` block with a `sql:` parameter containing a SELECT/GROUP BY query

#### Scenario: Model file includes join for derived table view (llm)
- **GIVEN** a semantic model with a relationship from "orders" to a derived table view
- **WHEN** the generate phase renders the model file
- **THEN** the model file contains a `join:` block inside the "orders" explore with `relationship:` and `sql_on:` parameters

### Requirement: Deterministic path does not emit LOD LookML

The system SHALL NOT emit LookML for LOD fields when running without LLM (`--mode deterministic`) **EXCEPT** for simple FIXED LODs that match the deterministic parser. Simple FIXED LODs that match `parse_simple_fixed_lod()` SHALL produce derived-table views, relationships, and reclassified dimension fields deterministically. Non-matching LOD fields remain `needs_human_review` with a descriptive reason.

#### Scenario: Simple FIXED LOD is handled deterministically
- **GIVEN** a field with formula `{FIXED [Customer ID] : SUM([Sales])}` in deterministic mode
- **WHEN** the baseline builder processes the field
- **THEN** a derived-table view is created, a relationship is added, and the field is reclassified as a dimension with `confidence=1.0` and `needs_human_review=False`

#### Scenario: Complex LOD still skipped by deterministic renderer
- **GIVEN** a field with formula `SUM([Sales]) / {FIXED [Region] : SUM([Sales])}` in deterministic mode
- **WHEN** `render_view()` processes the field
- **THEN** the field is excluded from the output (added to `excluded_fields`)

#### Scenario: INCLUDE LOD still skipped by deterministic renderer
- **GIVEN** a field with `lookml_type="derived_table"` originating from an INCLUDE LOD
- **WHEN** `render_view()` processes the field
- **THEN** the field is excluded from the output (added to `excluded_fields`)

#### Scenario: Simple FIXED LOD produces supported result in translate_formula
- **GIVEN** a formula `{FIXED [Customer ID] : SUM([Sales])}`
- **WHEN** `translate_formula()` is called
- **THEN** the result has `status="supported"` and `sql_candidate` contains `SELECT customer_id, SUM(sales) ...`

#### Scenario: Embedded LOD still rejected by translate_formula
- **GIVEN** a formula `SUM([Sales]) / {FIXED [Region] : SUM([Sales])}`
- **WHEN** `translate_formula()` is called
- **THEN** the result has `status="needs_human_review"` and `sql_candidate=None`

## MODIFIED Requirements

### Requirement: Update SUPPORTED_CALCULATIONS.md documentation

The LOD section in `docs/SUPPORTED_CALCULATIONS.md` SHALL be updated to reflect that LOD expressions are now LLM-assisted (opt-in) rather than fully unsupported.

#### Scenario: Documentation reflects LLM-assisted LOD support
- **GIVEN** the `SUPPORTED_CALCULATIONS.md` file
- **WHEN** its LOD section is inspected
- **THEN** it describes FIXED LOD as LLM-assisted with derived table output, and INCLUDE/EXCLUDE as best-effort with human review recommended
