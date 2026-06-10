## MODIFIED Requirements

### Requirement: Build deterministic baseline from raw inventory

The system SHALL produce a valid `EnrichedSemanticModel`-compatible dict from a single datasource dict in `raw_inventory` using only deterministic pipelines — no LLM calls. The baseline SHALL always contain at least one view with all fields from the datasource. When the datasource or its sibling datasources contain parameters, the baseline SHALL pass parameter context to the formula translator and include parameter metadata in the field schema. **When a field is classified as `lod_expression` and matches the simple FIXED LOD parser, the baseline SHALL emit additional derived-table views and relationships, and reclassify the original field as a dimension referencing the derived table.** When the `NormalizedSemanticLayer` contains `join_relationships` from multi-table splitting, the baseline SHALL include those relationships in the `EnrichedSemanticModel` output alongside any LOD-derived relationships.

#### Scenario: Plain fields are classified deterministically
- **WHEN** a datasource contains plain fields with role and datatype metadata
- **THEN** each field is classified using `classify_field()` and mapped to a `FieldSchema` with the correct `lookml_type`, `confidence`, and `reasoning`

#### Scenario: Calculated fields are classified and translated
- **WHEN** a datasource contains calculated fields with formulas
- **THEN** each field is classified using `classify_field()` and its formula is translated using `translate_formula()`, with the SQL candidate stored in `FieldSchema.sql`

#### Scenario: Calculated fields referencing parameters emit liquid syntax
- **WHEN** a calculated field's formula references a known parameter (e.g., `[Parameter 1]`)
- **THEN** the `FieldSchema.sql` contains `{% parameter <normalized_name> %}` instead of a bare column ref

#### Scenario: Parameter fields produce parameter metadata in FieldSchema
- **WHEN** a parameter is included in the baseline
- **THEN** the `FieldSchema` has `is_parameter=True`, `lookml_type="parameter"`, `param_type` matching the LookML type, `param_default` with the default value, and `param_allowed_values` for list parameters

#### Scenario: Parameter field has lookml_type "parameter"
- **WHEN** a parameter field with `is_parameter=True` is processed by `_build_parameter_field_dict`
- **THEN** the resulting dict has `lookml_type="parameter"` (not `"dimension"`)

#### Scenario: Parameter field validates against EnrichedSemanticModel
- **WHEN** a baseline containing a parameter field with `lookml_type="parameter"` is constructed
- **THEN** it successfully validates as `EnrichedSemanticModel(**result)` without errors

#### Scenario: Parameter lookml_type flows to field_mapping.csv
- **WHEN** `build_result()` assembles field_mappings from views containing parameter fields
- **THEN** the field mapping row has `target_lookml_object="parameter"` and `classification="parameter"`

#### Scenario: Unsupported formulas are flagged
- **WHEN** a calculated field contains table calculations or LOD expressions
- **THEN** the field's `lookml_type` is `"unsupported"`, `migration_risk` is `"high"`, and `needs_human_review` is `True`

#### Scenario: Names are normalized to snake_case
- **WHEN** fields are processed from the raw inventory
- **THEN** `FieldSchema.name` contains the normalized snake_case identifier and `FieldSchema.original_name` preserves the original Tableau display name

#### Scenario: Date fields produce dimension_group metadata
- **WHEN** a field has datatype `"date"` or `"datetime"`
- **THEN** `lookml_type` is `"dimension_group"` and `timeframes` is `["raw", "date", "week", "month", "quarter", "year"]`

#### Scenario: Output validates against EnrichedSemanticModel schema
- **WHEN** the baseline builder returns a dict (including derived-table views from FIXED LODs)
- **THEN** it successfully validates as `EnrichedSemanticModel(**result)` without errors

#### Scenario: Simple FIXED LOD expands baseline to multi-view output
- **WHEN** a calculated field is `{FIXED [Customer ID] : SUM([Sales])}` and matches the simple FIXED LOD parser
- **THEN** the baseline output contains additional views (derived tables) and relationships, and the original field is reclassified as `lookml_type="dimension"` with `confidence=1.0`

#### Scenario: Non-matching LOD retains derived_table type for LLM
- **WHEN** a calculated field is `SUM([Sales]) / {FIXED [Region] : SUM([Sales])}` (embedded LOD, does not match parser)
- **THEN** the field retains `lookml_type="derived_table"`, `needs_human_review=True`, `confidence=0.0`

#### Scenario: No LLM calls are made
- **WHEN** the baseline builder is invoked
- **THEN** no LLM provider or LangChain model is instantiated or called

#### Scenario: Join-derived relationships are included in baseline output
- **WHEN** the `NormalizedSemanticLayer` has `join_relationships` from multi-table splitting
- **THEN** the `EnrichedSemanticModel` includes those relationships with `confidence=1.0` and `reasoning` indicating deterministic extraction

#### Scenario: Multi-table baseline produces one view per split datasource
- **WHEN** a multi-table datasource has been split into 7 NormalizedDatasource objects
- **THEN** the baseline produces 7 views, each with fields belonging to that table only
