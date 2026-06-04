## MODIFIED Requirements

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

## ADDED Requirements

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

#### Scenario: Baseline sets no primary key when no candidates exist
- **WHEN** no field in a view matches primary key heuristics
- **THEN** all fields have `primary_key` set to `False`
