## MODIFIED Requirements

### Requirement: Parameter fields produce parameter metadata in FieldSchema

When a parameter is included in the baseline, the `FieldSchema` SHALL have `is_parameter=True`, `lookml_type="parameter"`, `param_type` matching the LookML type, `param_default` with the default value, and `param_allowed_values` for list parameters.

#### Scenario: Parameter field has lookml_type "parameter"
- **WHEN** a parameter field with `is_parameter=True` is processed by `_build_parameter_field_dict`
- **THEN** the resulting dict has `lookml_type="parameter"` (not `"dimension"`)

#### Scenario: Parameter field validates against EnrichedSemanticModel
- **WHEN** a baseline containing a parameter field with `lookml_type="parameter"` is constructed
- **THEN** it successfully validates as `EnrichedSemanticModel(**result)` without errors

#### Scenario: Parameter lookml_type flows to field_mapping.csv
- **WHEN** `build_result()` assembles field_mappings from views containing parameter fields
- **THEN** the field mapping row has `target_lookml_object="parameter"` and `classification="parameter"`

### Requirement: Measure type inference uses worksheet derivation signal

The system SHALL extract the `derivation` attribute from worksheet `<column>` elements and use it as an additional tier in the `_infer_measure_type` cascade, between the aggregation attribute (Tier 1) and name heuristics (Tier 2).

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
