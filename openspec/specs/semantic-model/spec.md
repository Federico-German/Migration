## ADDED Requirements

### Requirement: Normalize Tableau metadata into an intermediate representation

The system SHALL convert raw Tableau metadata into a normalized intermediate representation that includes stable IDs and normalized identifiers for workbook, dashboard, worksheet, data source, table, field, calculated field, parameter, filter, relationship or join, migration decision, and warning objects.

#### Scenario: Every object receives a stable internal ID
- **WHEN** normalization runs over an inventory
- **THEN** every normalized object has a stable internal ID with a human-readable type prefix (e.g., `workbook_`, `dashboard_`, `field_`)

#### Scenario: Display names are normalized to valid identifiers
- **WHEN** an original Tableau display name contains spaces, mixed case, or special characters
- **THEN** the normalized identifier is `snake_case`, ASCII-only, and matches `[a-z][a-z0-9_]*`

#### Scenario: Original names are preserved
- **WHEN** an object is normalized
- **THEN** the original Tableau display name is retained on a `label` field alongside the normalized identifier

### Requirement: Resolve duplicate names deterministically

The system SHALL resolve identifier collisions deterministically and SHALL produce identical resolved names across runs for the same input.

#### Scenario: Two fields normalize to the same identifier
- **WHEN** two fields in the same scope normalize to the same identifier
- **THEN** the second field receives a deterministic suffix (e.g., `_2`) chosen by source ordinal, and subsequent collisions continue with `_3`, `_4`, ...

#### Scenario: Identical input produces identical IDs and identifiers
- **WHEN** the same inventory is normalized twice
- **THEN** the generated IDs and normalized identifiers are identical

### Requirement: Tolerate missing optional metadata during normalization

The system SHALL continue normalization when optional metadata is missing and SHALL record structured warnings.

#### Scenario: Missing optional metadata records a warning
- **WHEN** an inventory object is missing optional fields
- **THEN** normalization continues, the object is included, and a warning entry references the affected object and missing field

### Requirement: Build a semantic graph from the normalized representation

The system SHALL build a semantic graph whose node types include workbook, dashboard, worksheet, data source, table, field, calculated field, parameter, and filter, and whose edge types include dashboard-contains-worksheet, worksheet-uses-field, calculated-field-depends-on-field, data-source-contains-field, data-source-references-table, field-belongs-to-data-source, calculated-field-depends-on-parameter (cross-datasource), and parameter-used-by-calculated-field (when detectable).

#### Scenario: Expected nodes exist
- **WHEN** a normalized workbook is converted into a semantic graph
- **THEN** every workbook, dashboard, worksheet, data source, table, field, calculated field, parameter, and filter present in the normalized model exists as a node in the graph

#### Scenario: Dashboard-to-worksheet edges exist
- **WHEN** a dashboard contains a worksheet
- **THEN** the graph contains a `dashboard_contains_worksheet` edge from the dashboard node to the worksheet node

#### Scenario: Worksheet-to-field edges exist
- **WHEN** a worksheet uses a field
- **THEN** the graph contains a `worksheet_uses_field` edge from the worksheet node to the field node

#### Scenario: Calculated-field dependencies are edges
- **WHEN** a calculated field references another field by name within the same datasource
- **THEN** the graph contains a `calculated_field_depends_on_field` edge from the calculated field to each referenced field

#### Scenario: Cross-datasource parameter dependencies are edges
- **WHEN** a calculated field in one datasource references a parameter that lives in a different datasource (e.g., the Parameters datasource)
- **THEN** the graph contains a `calculated_field_depends_on_parameter` edge from the calculated field to the parameter field node

#### Scenario: Parameter dependency edge is not silently dropped
- **WHEN** a calculated field has `referenced_fields` containing `"[Parameter 1]"` and `Parameter 1` exists in the `Parameters` datasource
- **THEN** the graph contains an edge for that dependency (the lookup falls back to a global cross-datasource index when the same-datasource lookup fails)

### Requirement: Semantic graph is JSON-serializable and deterministic

The system SHALL serialize the semantic graph to a stable JSON representation and SHALL produce identical JSON for identical input.

#### Scenario: Graph serializes to JSON
- **WHEN** the semantic graph is serialized
- **THEN** the resulting JSON contains a `nodes` array and an `edges` array, with each node carrying `id`, `type`, `name`, and each edge carrying `source`, `target`, `type`

#### Scenario: Serialization is deterministic
- **WHEN** the same input is serialized twice
- **THEN** the resulting JSON strings are byte-identical (with sorted node and edge ordering)

### Requirement: NormalizedField carries parameter metadata

The system SHALL propagate parameter identity through the normalized model via optional fields on `NormalizedField`: `is_parameter`, `param_domain_type`, `param_default_value`, `param_allowed_values`, `param_range`.

#### Scenario: Parameter field is flagged
- **WHEN** a `ParameterInventory` is normalized
- **THEN** the resulting `NormalizedField` has `is_parameter=True` and the corresponding `param_domain_type`, `param_default_value`, etc. populated

#### Scenario: Non-parameter fields are unchanged
- **WHEN** a regular field or calculated field is normalized
- **THEN** `is_parameter` is `False` and all `param_*` fields are `None`

### Requirement: Semantic model construction is LLM-free

The system SHALL NOT call OpenAI during normalization or semantic graph construction.

#### Scenario: No LLM calls during normalization or graph build
- **WHEN** the normalization or semantic graph stages run
- **THEN** no OpenAI provider method is invoked

## Requirement: Top-level normalized model supports multiple source types

The system SHALL use `NormalizedSemanticLayer` (replacing `NormalizedWorkbook`) as the top-level normalized model. It SHALL include a `source_type` field indicating the provenance of the input (`"workbook"`, `"datasource"`, or `"combined"`).

#### Scenario: Workbook-only input produces source_type "workbook"
- **GIVEN** input from a `.twb`/`.twbx` file only
- **WHEN** normalization runs
- **THEN** the resulting `NormalizedSemanticLayer` has `source_type="workbook"` with populated datasources, worksheets, and dashboards

#### Scenario: TDS-only input produces source_type "datasource"
- **GIVEN** input from a `.tds`/`.tdsx` file only
- **WHEN** normalization runs
- **THEN** the resulting `NormalizedSemanticLayer` has `source_type="datasource"`, populated datasources, and empty worksheets/dashboards

#### Scenario: Combined input produces source_type "combined"
- **GIVEN** input from both a workbook and a TDS file (merged)
- **WHEN** normalization runs
- **THEN** the resulting `NormalizedSemanticLayer` has `source_type="combined"` with datasources from the TDS and worksheets/dashboards from the workbook

#### Scenario: NormalizedSemanticLayer is backward compatible
- **GIVEN** a `NormalizedSemanticLayer` produced from a workbook-only input
- **WHEN** downstream consumers (graph builder, LookML writer) process it
- **THEN** behavior is identical to the previous `NormalizedWorkbook` output

## Requirement: Semantic graph handles missing worksheets/dashboards gracefully

The system SHALL build a semantic graph from a `NormalizedSemanticLayer` even when worksheets and dashboards are empty (TDS-only case). The graph SHALL contain datasource and field nodes with their edges but no worksheet or dashboard nodes.

#### Scenario: TDS-only graph has no worksheet/dashboard nodes
- **GIVEN** a `NormalizedSemanticLayer` with `source_type="datasource"` and empty worksheets/dashboards
- **WHEN** `build_graph()` is called
- **THEN** the graph contains datasource nodes, field nodes, and `datasource_contains_field` edges, but no worksheet or dashboard nodes

#### Scenario: Combined graph has full structure
- **GIVEN** a `NormalizedSemanticLayer` with `source_type="combined"` and populated worksheets/dashboards
- **WHEN** `build_graph()` is called
- **THEN** the graph contains all node types and edge types as before
