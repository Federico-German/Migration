## MODIFIED Requirements

### Requirement: Top-level normalized model supports multiple source types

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

### Requirement: Semantic graph handles missing worksheets/dashboards gracefully

The system SHALL build a semantic graph from a `NormalizedSemanticLayer` even when worksheets and dashboards are empty (TDS-only case). The graph SHALL contain datasource and field nodes with their edges but no worksheet or dashboard nodes.

#### Scenario: TDS-only graph has no worksheet/dashboard nodes
- **GIVEN** a `NormalizedSemanticLayer` with `source_type="datasource"` and empty worksheets/dashboards
- **WHEN** `build_graph()` is called
- **THEN** the graph contains datasource nodes, field nodes, and `datasource_contains_field` edges, but no worksheet or dashboard nodes

#### Scenario: Combined graph has full structure
- **GIVEN** a `NormalizedSemanticLayer` with `source_type="combined"` and populated worksheets/dashboards
- **WHEN** `build_graph()` is called
- **THEN** the graph contains all node types and edge types as before
