## ADDED Requirements

### Requirement: Generate LookML artifacts for supported objects

The system SHALL generate initial LookML files including a model file, one or more view files, explore definitions, dimensions, measures, date dimension groups, parameter blocks, and bin/tier dimensions for supported semantic objects.

#### Scenario: Data source produces a view file
- **WHEN** a table-like data source is processed
- **THEN** a LookML view file is generated under `output/lookml/views/` whose `sql_table_name` references the data source's extracted schema and table name (e.g., `PUBLIC.ORDERS`), falling back to the datasource name only when no table metadata is available

#### Scenario: Dimension field produces a LookML dimension
- **WHEN** a field is classified `dimension`
- **THEN** the corresponding view file contains a `dimension:` block with type matching the source field (e.g., `string`, `number`)

#### Scenario: Measure field produces a LookML measure
- **WHEN** a field is classified `measure` with a known aggregation
- **THEN** the corresponding view file contains a `measure:` block with the matching `type` (e.g., `sum`, `average`)

#### Scenario: Date field produces a LookML dimension_group
- **WHEN** a field is classified `date_dimension_group`
- **THEN** the corresponding view file contains a `dimension_group:` block of `type: time` with a `timeframes` list including at least `raw, date, week, month, quarter, year`

#### Scenario: Supported calculated measure produces SQL candidate
- **WHEN** a calculated field is classified `calculated_measure` and its translation succeeded
- **THEN** the view file contains a `measure:` block whose `sql:` clause uses LookML field references (e.g., `${total_profit} / NULLIF(${total_sales}, 0)`)

#### Scenario: Parameter produces a LookML parameter block
- **WHEN** a normalized field has `is_parameter=True`
- **THEN** the view file contains a `parameter:` block with the correct LookML type, `default_value`, and `allowed_value` blocks (for list parameters)

#### Scenario: Parameter blocks precede dimensions in view output
- **WHEN** a view contains both parameters and regular fields
- **THEN** `parameter:` blocks appear after `sql_table_name` and before any `dimension:`, `measure:`, or `dimension_group:` blocks

#### Scenario: Parameter-only view omits sql_table_name
- **WHEN** a view contains only `parameter:` blocks and no regular fields
- **THEN** the view file does not include a `sql_table_name:` line

#### Scenario: Liquid tags are preserved during field-reference substitution
- **WHEN** a SQL candidate contains `{% parameter name %}` liquid tags alongside bare column refs
- **THEN** `_tableau_refs_to_lookml()` converts bare column refs to `${field}` syntax but leaves `{% ... %}` content unchanged

#### Scenario: Static bin field renders as tier dimension
- **WHEN** a field has `calculation_class="bin"` with `bin_size=5297` and `bin_peg=0`
- **THEN** the view file contains a `dimension:` block with `type: tier`, a `tiers:` list computed from the bin size, `style: integer`, and `sql:` referencing the source column derived from the field's formula

#### Scenario: Dynamic bin field renders with liquid parameter SQL
- **WHEN** a field has `calculation_class="bin"` with `bin_size_parameter` resolving to a known parameter name
- **THEN** the view file contains a `dimension:` block with `type: number` and `sql:` using `FLOOR(... / {% parameter <name> %}) * {% parameter <name> %}`

#### Scenario: Renderer handles "parameter" lookml_type gracefully
- **WHEN** a field in the semantic model has `lookml_type="parameter"` and `is_parameter=True`
- **THEN** the renderer emits a `parameter:` block (via `is_parameter` check) and does not emit a `dimension:` or `measure:` block

### Requirement: Exclude unsupported items from valid LookML

The system SHALL NOT emit any unsupported or `needs_human_review` field as a valid production LookML dimension, measure, or dimension_group, and SHALL document them in the unsupported features report instead.

#### Scenario: Unsupported field is documented, not emitted
- **WHEN** a field is classified `unsupported` or `needs_human_review`
- **THEN** no LookML block is written for that field in any view file, and an entry appears in `reports/unsupported_features.md`

### Requirement: Preserve traceability to original Tableau names

The system SHALL preserve the original Tableau display name for each generated LookML object via a `label:` parameter or an inline comment.

#### Scenario: Original Tableau name appears as a label
- **WHEN** a LookML dimension, measure, or dimension_group is generated
- **THEN** its `label:` parameter contains the original Tableau display name (or a comment carries the original name when `label:` would conflict)

### Requirement: Organize LookML into a project-like structure

The system SHALL write LookML artifacts under a project-like folder structure with `models/` and `views/` subfolders.

#### Scenario: Output folder structure
- **WHEN** a migration run completes
- **THEN** `output/lookml/models/migrated.model.lkml` exists and `output/lookml/views/` contains one `*.view.lkml` per generated view

### Requirement: Validate identifier uniqueness during generation

The system SHALL fail validation when duplicate LookML identifiers exist within the same scope, or SHALL deterministically resolve names so that no duplicates remain.

#### Scenario: Duplicate identifiers cause validation failure
- **WHEN** two LookML objects in the same view or model would share an identifier
- **THEN** generation either resolves the collision deterministically (preferred) or validation fails with a clear message referencing both objects

### Requirement: LookML generation is deterministic

The system SHALL produce byte-identical LookML output for identical inputs, excluding timestamps which SHALL NOT appear in LookML files.

#### Scenario: Identical input produces identical LookML
- **WHEN** the same normalized semantic model is rendered twice
- **THEN** the resulting `.lkml` files are byte-identical
