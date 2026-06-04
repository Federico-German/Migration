## ADDED Requirements

### Requirement: Build deterministic baseline from raw inventory

The system SHALL produce a valid `EnrichedSemanticModel`-compatible dict from a single datasource dict in `raw_inventory` using only deterministic pipelines — no LLM calls. The baseline SHALL always contain at least one view with all fields from the datasource.

#### Scenario: Plain fields are classified deterministically
- **WHEN** a datasource contains plain fields with role and datatype metadata
- **THEN** each field is classified using `classify_field()` and mapped to a `FieldSchema` with the correct `lookml_type`, `confidence`, and `reasoning`

#### Scenario: Calculated fields are classified and translated
- **WHEN** a datasource contains calculated fields with formulas
- **THEN** each field is classified using `classify_field()` and its formula is translated using `translate_formula()`, with the SQL candidate stored in `FieldSchema.sql`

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
- **WHEN** the baseline builder returns a dict
- **THEN** it successfully validates as `EnrichedSemanticModel(**result)` without errors

#### Scenario: No LLM calls are made
- **WHEN** the baseline builder is invoked
- **THEN** no LLM provider or LangChain model is instantiated or called

### Requirement: Category-to-LookML-type mapping

The system SHALL map `ClassificationResult.category` values to `FieldSchema.lookml_type` values using a deterministic lookup table.

#### Scenario: All classification categories have a mapping
- **WHEN** `classify_field()` returns any of its documented categories (`dimension`, `measure`, `date_dimension_group`, `calculated_dimension`, `calculated_measure`, `unsupported`, `needs_human_review`)
- **THEN** the mapping produces a valid `LookMLType` literal value

#### Scenario: Measure type is inferred from datatype
- **WHEN** a field is classified as `measure` and has datatype `"integer"` or `"real"`
- **THEN** `measure_type` is `"sum"`

#### Scenario: Unknown categories default safely
- **WHEN** an unexpected category string is encountered
- **THEN** the mapping defaults to `lookml_type="dimension"` with `needs_human_review=True`

### Requirement: Rehydrate inventory models from raw_inventory dict

The system SHALL reconstruct `DatasourceInventory` (with `FieldRef` and `CalculatedFieldInventory` children) from the plain dict stored in `state["raw_inventory"]["datasources"][i]` using Pydantic `model_validate()`.

#### Scenario: Round-trip through model_dump and model_validate
- **WHEN** a `DatasourceInventory` is serialized via `model_dump()` and then reconstructed via `DatasourceInventory.model_validate()`
- **THEN** all fields, calculated fields, and metadata are preserved

#### Scenario: Redacted fields do not break rehydration
- **WHEN** the raw_inventory dict has connection fields replaced with `"[REDACTED]"`
- **THEN** rehydration succeeds and the redacted values are preserved as strings
