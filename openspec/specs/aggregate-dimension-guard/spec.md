## ADDED Requirements

### Requirement: Aggregate functions in dimensions are emitted as measures
The system SHALL detect SQL aggregate functions (`SUM`, `COUNT`, `AVG`, `MIN`, `MAX`, `COUNT_DISTINCT`) in translated field SQL and SHALL emit such fields as `measure:` blocks regardless of the original Tableau role.

#### Scenario: Dimension with SUM in SQL becomes a measure
- **WHEN** a calculated field has `role="dimension"` and its translated SQL contains `SUM(profit) / NULLIF(SUM(sales), 0)`
- **THEN** the renderer emits a `measure:` block (not `dimension:`) with `type: number`

#### Scenario: Dimension with COUNT in SQL becomes a measure
- **WHEN** a calculated field has `role="dimension"` and its translated SQL contains `COUNT(customer_id)`
- **THEN** the renderer emits a `measure:` block (not `dimension:`)

#### Scenario: Dimension without aggregates stays a dimension
- **WHEN** a calculated field has `role="dimension"` and its translated SQL contains `profit / quantity` (no aggregate functions)
- **THEN** the renderer emits a `dimension:` block as normal

#### Scenario: Measure with aggregates stays a measure
- **WHEN** a calculated field has `role="measure"` and its translated SQL contains `SUM(profit)`
- **THEN** the renderer emits a `measure:` block (no change in behavior)

### Requirement: Baseline builder detects aggregate-in-dimension
The agent baseline builder SHALL detect aggregate functions in translated SQL and set `lookml_type` to `measure` when aggregates are present, regardless of the classification category.

#### Scenario: Baseline overrides dimension to measure for aggregate SQL
- **WHEN** `build_deterministic_baseline` processes a field classified as `calculated_dimension` whose translated SQL contains `SUM(...)`
- **THEN** the field dict has `lookml_type="measure"` and `measure_type="number"`
