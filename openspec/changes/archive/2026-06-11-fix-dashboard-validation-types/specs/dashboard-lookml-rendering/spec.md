## MODIFIED Requirements

### Requirement: Map Tableau mark types to Looker visualization types

The system SHALL map Tableau worksheet mark types to Looker dashboard visualization types using a deterministic lookup table. Unrecognized or missing mark types SHALL fall back to `looker_column` with a comment indicating the original mark type.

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

#### Scenario: Text mark maps to single_value
- **WHEN** a worksheet has `mark_type="Text"`
- **THEN** the dashboard element `type` is `single_value`

#### Scenario: Map mark maps to looker_map
- **WHEN** a worksheet has `mark_type="Map"`
- **THEN** the dashboard element `type` is `looker_map`

#### Scenario: Polygon mark maps to looker_map
- **WHEN** a worksheet has `mark_type="Polygon"`
- **THEN** the dashboard element `type` is `looker_map`

#### Scenario: Automatic mark falls back to looker_column with comment
- **WHEN** a worksheet has `mark_type="Automatic"`
- **THEN** the dashboard element `type` is `looker_column` and the output includes a comment `# Original Tableau mark: Automatic — verify visualization type`

#### Scenario: Missing mark type falls back to looker_column with comment
- **WHEN** a worksheet has `mark_type=None`
- **THEN** the dashboard element `type` is `looker_column` and the output includes a comment `# Original Tableau mark: unknown — verify visualization type`

#### Scenario: Mark type mapping is case-insensitive
- **WHEN** a worksheet has `mark_type="bar"` (lowercase)
- **THEN** the dashboard element `type` is `looker_bar`
