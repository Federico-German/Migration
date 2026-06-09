## MODIFIED Requirements

### Requirement: Detect and isolate unsupported and high-risk calculations

The system SHALL detect Tableau table calculations, complex or nested LOD expressions, calculations dependent on Tableau-specific addressing or partitioning behavior, and visual-level calculations, and SHALL mark them as `unsupported` or `needs_human_review` without emitting LookML for them. **Simple FIXED LOD formulas (matching `parse_simple_fixed_lod()`) SHALL be treated as `status="supported"` with a SQL candidate, rather than hard-rejected.**

#### Scenario: Table calculation is marked unsupported
- **WHEN** a calculated field uses a Tableau table-calculation function (e.g., `WINDOW_SUM`, `RUNNING_TOTAL`, `RANK`, `INDEX`)
- **THEN** the system marks it as `unsupported` or `needs_human_review` and records `reason` referencing the offending construct

#### Scenario: Simple FIXED LOD produces supported translation
- **WHEN** a calculated field is `{FIXED [Customer ID] : SUM([Sales])}`
- **THEN** the system produces `status="supported"` with `sql_candidate` containing derived-table SQL and `is_high_risk=False`

#### Scenario: Embedded LOD is detected as high risk
- **WHEN** a calculated field uses `{FIXED}` syntax embedded in a larger expression (e.g., `SUM([Sales]) / {FIXED [Region] : SUM([Sales])}`)
- **THEN** the system detects it, classifies it as high risk, and marks it as `needs_human_review`

#### Scenario: INCLUDE LOD is detected as high risk
- **WHEN** a calculated field uses `{INCLUDE [dim] : AGG([measure])}` syntax
- **THEN** the system marks it as `needs_human_review` with `is_high_risk=True`

#### Scenario: EXCLUDE LOD is detected as high risk
- **WHEN** a calculated field uses `{EXCLUDE [dim] : AGG([measure])}` syntax
- **THEN** the system marks it as `needs_human_review` with `is_high_risk=True`

#### Scenario: Unsupported calculation never produces valid LookML
- **WHEN** a calculation is marked `unsupported`
- **THEN** no LookML dimension, measure, or dimension group is generated for it, and an entry is added to the unsupported features report
