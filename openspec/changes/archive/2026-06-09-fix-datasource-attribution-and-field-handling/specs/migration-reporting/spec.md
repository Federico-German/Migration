## MODIFIED Requirements

### Requirement: Field mapping report content

The system SHALL include in `field_mapping.csv` one row per unique source field with the columns: `tableau_name`, `normalized_name`, `target_lookml_object`, `classification`, `confidence`, `status`. Parameter fields SHALL have `target_lookml_object` and `classification` set to `"parameter"`. The CSV SHALL NOT contain duplicate rows caused by the same field appearing in multiple views due to cross-datasource contamination.

#### Scenario: Field mapping rows are populated
- **WHEN** a migrated field is recorded
- **THEN** its row in `field_mapping.csv` contains all six required columns

#### Scenario: Parameter field is classified as "parameter" in CSV
- **WHEN** a parameter field with `is_parameter=True` and `lookml_type="parameter"` is included in the semantic model
- **THEN** its `field_mapping.csv` row has `target_lookml_object="parameter"` and `classification="parameter"`

#### Scenario: Parameter field status is "mapped"
- **WHEN** a parameter field appears in the CSV
- **THEN** its `status` column is `"mapped"` (not `"unsupported"`)

#### Scenario: No duplicate rows from cross-datasource fields
- **WHEN** a workbook has multiple datasources and the pipeline correctly attributes fields to their owning datasource
- **THEN** `field_mapping.csv` contains exactly one row per unique field, and the total field count matches the sum of unique fields across all datasources

#### Scenario: Total field count matches unique fields
- **WHEN** a workbook has 34 fields in the main datasource and 1 parameter in the Parameters datasource
- **THEN** `field_mapping.csv` contains exactly 35 rows (excluding the header)
