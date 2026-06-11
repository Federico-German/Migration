## ADDED Requirements

### Requirement: Map Tableau mark types to Looker visualization types

The system SHALL map Tableau worksheet mark types to Looker dashboard visualization types using a deterministic lookup table. Unrecognized or missing mark types SHALL fall back to `looker_bar` with a comment indicating the original mark type.

#### Scenario: Bar mark maps to looker_bar
- **WHEN** a worksheet has `mark_type="Bar"`
- **THEN** the dashboard element `type` is `looker_bar`

#### Scenario: Pie mark maps to looker_pie
- **WHEN** a worksheet has `mark_type="Pie"`
- **THEN** the dashboard element `type` is `looker_pie`

#### Scenario: Area mark maps to looker_area
- **WHEN** a worksheet has `mark_type="Area"`
- **THEN** the dashboard element `type` is `looker_area`

#### Scenario: Line mark maps to looker_line
- **WHEN** a worksheet has `mark_type="Line"`
- **THEN** the dashboard element `type` is `looker_line`

#### Scenario: Square mark maps to looker_grid
- **WHEN** a worksheet has `mark_type="Square"`
- **THEN** the dashboard element `type` is `looker_grid`

#### Scenario: Circle mark maps to looker_scatter
- **WHEN** a worksheet has `mark_type="Circle"`
- **THEN** the dashboard element `type` is `looker_scatter`

#### Scenario: Text mark maps to looker_single_value
- **WHEN** a worksheet has `mark_type="Text"`
- **THEN** the dashboard element `type` is `looker_single_value`

#### Scenario: Map mark maps to looker_geo
- **WHEN** a worksheet has `mark_type="Map"`
- **THEN** the dashboard element `type` is `looker_geo`

#### Scenario: Automatic mark falls back to looker_bar with comment
- **WHEN** a worksheet has `mark_type="Automatic"`
- **THEN** the dashboard element `type` is `looker_bar` and the output includes a comment `# Original Tableau mark: Automatic — verify visualization type`

#### Scenario: Missing mark type falls back to looker_bar with comment
- **WHEN** a worksheet has `mark_type=None`
- **THEN** the dashboard element `type` is `looker_bar` and the output includes a comment `# Original Tableau mark: unknown — verify visualization type`

#### Scenario: Mark type mapping is case-insensitive
- **WHEN** a worksheet has `mark_type="bar"` (lowercase)
- **THEN** the dashboard element `type` is `looker_bar`

### Requirement: Render a dashboard LookML file from a NormalizedDashboard

The system SHALL render a `.dashboard.lkml` file for each `NormalizedDashboard` in the semantic layer. Each file SHALL contain a dashboard definition with `title`, `layout: newspaper`, and one `elements` entry per referenced worksheet.

#### Scenario: Dashboard with multiple worksheets produces complete LookML
- **WHEN** a `NormalizedDashboard` references 3 worksheets with mark types Bar, Pie, and Area
- **THEN** the output contains a `- dashboard:` block with `title`, `layout: newspaper`, and 3 `elements` entries with correct `type` values

#### Scenario: Each element references the correct explore
- **WHEN** a worksheet's primary datasource normalizes to view name `attrition_data`
- **THEN** the corresponding dashboard element has `explore: attrition_data`

#### Scenario: Each element has a model reference
- **WHEN** a dashboard element is rendered
- **THEN** it includes `model: migrated`

#### Scenario: Each element includes normalized field list
- **WHEN** a worksheet uses fields `[Attrition]`, `[Department]`, and `[EmployeeCount]`
- **THEN** the dashboard element `fields` list contains the normalized LookML-qualified names (e.g., `view_name.attrition`, `view_name.department`, `view_name.employee_count`)

#### Scenario: Parameter fields are excluded from element field lists
- **WHEN** a worksheet references both regular fields and parameter fields
- **THEN** only regular fields appear in the dashboard element's `fields` list

#### Scenario: Dashboard with no worksheets produces empty elements
- **WHEN** a `NormalizedDashboard` has an empty `worksheet_names` list
- **THEN** the output contains a valid dashboard block with an empty `elements` list

#### Scenario: Dashboard element name is the normalized worksheet name
- **WHEN** a worksheet is named "No. of employees by Age group"
- **THEN** the dashboard element `name` is `no_of_employees_by_age_group`

#### Scenario: Worksheets not found in normalized model are skipped with warning
- **WHEN** a `NormalizedDashboard` references a worksheet name that does not exist in the normalized worksheets list
- **THEN** that worksheet is skipped and a warning is recorded

### Requirement: Dashboard generation is deterministic and LLM-free

The system SHALL produce identical dashboard LookML output for identical input and SHALL NOT call any LLM provider during dashboard rendering.

#### Scenario: Identical input produces identical dashboard output
- **WHEN** the same `NormalizedSemanticLayer` is rendered twice
- **THEN** the resulting dashboard LookML strings are byte-identical

#### Scenario: No LLM calls during dashboard generation
- **WHEN** the dashboard rendering function executes
- **THEN** no LLM provider method is invoked
