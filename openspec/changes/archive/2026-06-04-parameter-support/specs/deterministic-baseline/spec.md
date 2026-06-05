## MODIFIED Requirements

### Requirement: Build deterministic baseline from raw inventory

The system SHALL produce a valid `EnrichedSemanticModel`-compatible dict from a single datasource dict in `raw_inventory` using only deterministic pipelines — no LLM calls. The baseline SHALL always contain at least one view with all fields from the datasource. When the datasource or its sibling datasources contain parameters, the baseline SHALL pass parameter context to the formula translator and include parameter metadata in the field schema.

#### Scenario: Plain fields are classified deterministically
- **WHEN** a datasource contains plain fields with role and datatype metadata
- **THEN** each field is classified using `classify_field()` and mapped to a `FieldSchema` with the correct `lookml_type`, `confidence`, and `reasoning`

#### Scenario: Calculated fields are classified and translated
- **WHEN** a datasource contains calculated fields with formulas
- **THEN** each field is classified using `classify_field()` and its formula is translated using `translate_formula()`, with the SQL candidate stored in `FieldSchema.sql`

#### Scenario: Calculated fields referencing parameters emit liquid syntax
- **WHEN** a calculated field's formula references a known parameter (e.g., `[Parameter 1]`)
- **THEN** the `FieldSchema.sql` contains `{% parameter <normalized_name> %}` instead of a bare column ref

#### Scenario: Unsupported formulas are flagged
- **WHEN** a calculated field contains table calculations or LOD expressions
- **THEN** the field's `lookml_type` is `"unsupported"`, `migration_risk` is `"high"`, and `needs_human_review` is `True`

#### Scenario: Names are normalized to snake_case
- **WHEN** fields are processed from the raw inventory
- **THEN** `FieldSchema.name` contains the normalized snake_case identifier and `FieldSchema.original_name` preserves the original Tableau display name

#### Scenario: Date fields produce dimension_group metadata
- **WHEN** a field has datatype `"date"` or `"datetime"`
- **THEN** `lookml_type` is `"dimension_group"` and `timeframes` is `["raw", "date", "week", "month", "quarter", "year"]`

#### Scenario: Parameter fields produce parameter metadata in FieldSchema
- **WHEN** a parameter is included in the baseline
- **THEN** the `FieldSchema` has `is_parameter=True`, `param_type` matching the LookML type, `param_default` with the default value, and `param_allowed_values` for list parameters

#### Scenario: Output validates against EnrichedSemanticModel schema
- **WHEN** the baseline builder returns a dict
- **THEN** it successfully validates as `EnrichedSemanticModel(**result)` without errors

#### Scenario: No LLM calls are made
- **WHEN** the baseline builder is invoked
- **THEN** no LLM provider or LangChain model is instantiated or called
