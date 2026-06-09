## ADDED Requirements

### Requirement: Build deterministic baseline from raw inventory

The system SHALL produce a valid `EnrichedSemanticModel`-compatible dict from a single datasource dict in `raw_inventory` using only deterministic pipelines — no LLM calls. The baseline SHALL always contain at least one view with all fields from the datasource. When the datasource or its sibling datasources contain parameters, the baseline SHALL pass parameter context to the formula translator and include parameter metadata in the field schema. **When a field is classified as `lod_expression` and matches the simple FIXED LOD parser, the baseline SHALL emit additional derived-table views and relationships, and reclassify the original field as a dimension referencing the derived table.**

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

### Requirement: Category-to-LookML-type mapping

The system SHALL map `ClassificationResult.category` values to `FieldSchema.lookml_type` values using a deterministic lookup table.

#### Scenario: All classification categories have a mapping
- **WHEN** `classify_field()` returns any of its documented categories (`dimension`, `measure`, `date_dimension_group`, `calculated_dimension`, `calculated_measure`, `unsupported`, `needs_human_review`)
- **THEN** the mapping produces a valid `LookMLType` literal value

#### Scenario: Measure type is inferred from aggregation attribute first
- **WHEN** a field is classified as `measure` and has `aggregation="Count"` from Tableau metadata
- **THEN** `measure_type` is `"count"`

#### Scenario: Measure type falls back to field name heuristics
- **WHEN** a field is classified as `measure`, has no `aggregation` attribute, and is named `order_count`
- **THEN** `measure_type` is `"count"` (inferred from `*_count` suffix)

#### Scenario: Measure type falls back to datatype when no other signal
- **WHEN** a field is classified as `measure` with no `aggregation` attribute and no name pattern match
- **THEN** `measure_type` defaults based on datatype (`integer`/`real` → `"sum"`, `string` → `"count_distinct"`)

#### Scenario: Unknown categories default safely
- **WHEN** an unexpected category string is encountered
- **THEN** the mapping defaults to `lookml_type="dimension"` with `needs_human_review=True`

### Requirement: Measure type inference uses worksheet derivation signal

The system SHALL extract the `derivation` attribute from worksheet `<column>` and `<column-instance>` elements and use it as an additional tier in the `_infer_measure_type` cascade, between the aggregation attribute (Tier 1) and name heuristics (Tier 2).

#### Scenario: Worksheet derivation "Avg" produces average measure type
- **WHEN** a field has no `aggregation` attribute but a worksheet references it with `derivation="Avg"`
- **THEN** `_infer_measure_type` returns `"average"`

#### Scenario: Aggregation attribute still takes priority over derivation
- **WHEN** a field has `aggregation="Sum"` and a worksheet references it with `derivation="Avg"`
- **THEN** `_infer_measure_type` returns `"sum"` (Tier 1 wins)

#### Scenario: Fields with no derivation or aggregation fall through to existing heuristics
- **WHEN** a field has no `aggregation` attribute and no worksheet derivation signal
- **THEN** `_infer_measure_type` behavior is identical to the current cascade (name heuristics → datatype fallback)

### Requirement: Bin fields produce tier or dynamic dimension in baseline

The system SHALL detect fields with `calculation_class="bin"` and produce appropriate `FieldSchema` dicts: `type: tier` for static bins, dynamic SQL for parameter-driven bins.

#### Scenario: Static bin field in baseline
- **WHEN** a `NormalizedField` has `calculation_class="bin"` and `bin_size=5297`
- **THEN** the baseline `FieldSchema` has `lookml_type="dimension"`, `sql` containing `${TABLE}.<source_field>`, and bin metadata for the renderer to emit `type: tier`

#### Scenario: Dynamic bin field in baseline
- **WHEN** a `NormalizedField` has `calculation_class="bin"` and `bin_size_parameter` referencing a known parameter
- **THEN** the baseline `FieldSchema` has `lookml_type="dimension"` and `sql` containing `FLOOR(${TABLE}.<source_field> / {% parameter <name> %}) * {% parameter <name> %}`

### Requirement: Rehydrate inventory models from raw_inventory dict

The system SHALL reconstruct `DatasourceInventory` (with `FieldRef` and `CalculatedFieldInventory` children) from the plain dict stored in `state["raw_inventory"]["datasources"][i]` using Pydantic `model_validate()`.

#### Scenario: Round-trip through model_dump and model_validate
- **WHEN** a `DatasourceInventory` is serialized via `model_dump()` and then reconstructed via `DatasourceInventory.model_validate()`
- **THEN** all fields, calculated fields, and metadata are preserved

#### Scenario: Redacted fields do not break rehydration
- **WHEN** the raw_inventory dict has connection fields replaced with `"[REDACTED]"`
- **THEN** rehydration succeeds and the redacted values are preserved as strings

### Requirement: Calculated fields use caption for naming when available

The system SHALL use the Tableau `caption` attribute (when non-None) as the input to `normalize_identifier()` for calculated fields, instead of the internal Tableau name.

#### Scenario: Caption is used for calculated field name
- **WHEN** a calculated field has `name="[Calculation_1151795661855404035]"` and `caption="Profit Ratio"`
- **THEN** the normalized field name is `profit_ratio` and the label is `Profit Ratio`

#### Scenario: Internal name used when caption is absent
- **WHEN** a calculated field has `name="[Calculation_123]"` and `caption=None`
- **THEN** the normalized field name falls back to `normalize_identifier("[Calculation_123]")`

### Requirement: Primary key is detected per view in the baseline

The system SHALL detect and set `primary_key: True` on at most one field per view using deterministic heuristics during baseline construction.

#### Scenario: Baseline sets primary key for matching field
- **WHEN** a view contains a dimension field named `order_id` with datatype `integer`
- **THEN** the baseline output has that field's `primary_key` set to `True`

#### Scenario: Parameter-only datasource produces sql_table_name null in baseline view dict
- **WHEN** every field in a datasource has `is_parameter=True`
- **THEN** the baseline view dict has `sql_table_name: null` — not the datasource name
- **AND** the output still validates as `EnrichedSemanticModel` without errors

#### Scenario: Mixed datasource (parameters + regular fields) retains sql_table_name
- **WHEN** a datasource contains at least one field with `is_parameter=False` alongside parameter fields
- **THEN** `sql_table_name` is set from the datasource's connection metadata as normal

#### Scenario: Baseline sets no primary key when no candidates exist
- **WHEN** no field in a view matches primary key heuristics
- **THEN** all fields have `primary_key` set to `False`
