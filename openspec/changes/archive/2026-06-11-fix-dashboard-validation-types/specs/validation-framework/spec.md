## MODIFIED Requirements

### Requirement: LookML syntax sanity check

The system SHALL parse each generated `.lkml` file for basic syntax sanity (block balance, identifier validity, required parameters present) and SHALL fail validation when a file does not parse. Additionally, the system SHALL detect aggregate function calls (`SUM`, `COUNT`, `AVG`, `MIN`, `MAX`, `COUNT_DISTINCT`) inside `dimension:` blocks and report them as errors. The `type:` keyword checker SHALL recognize both field types (dimension/measure) and dashboard visualization types.

#### Scenario: Malformed LookML fails validation
- **WHEN** a generated `.lkml` file does not pass the syntax-sanity parser
- **THEN** validation fails and the report references the file and the failure location

#### Scenario: Aggregate function in dimension block fails validation
- **WHEN** a generated `.lkml` file contains a `dimension:` block whose `sql:` line includes `SUM(`, `COUNT(`, `AVG(`, `MIN(`, or `MAX(`
- **THEN** validation fails with a message identifying the dimension name and the aggregate function found

#### Scenario: Aggregate function in measure block passes validation
- **WHEN** a generated `.lkml` file contains a `measure:` block whose `sql:` line includes aggregate functions
- **THEN** validation passes (aggregates in measures are valid LookML)

#### Scenario: ELSEIF keyword in sql block fails validation
- **WHEN** a generated `.lkml` file contains a dimension or measure block whose `sql:` expression includes the keyword `ELSEIF`
- **THEN** validation fails with a message identifying the block name and the invalid keyword

#### Scenario: Valid CASE WHEN in sql block passes validation
- **WHEN** a generated `.lkml` file contains a block whose `sql:` expression uses `CASE WHEN ... WHEN ... ELSE ... END` (no ELSEIF)
- **THEN** the Tableau-keyword check passes

#### Scenario: ELSEIF in description does not fail validation
- **WHEN** a generated `.lkml` file contains the string `ELSEIF` only inside a `description:` field (not in `sql:`)
- **THEN** validation passes — only `sql:` expressions are checked for invalid keywords

#### Scenario: Dashboard visualization type passes validation
- **WHEN** a `.dashboard.lkml` file contains `type: looker_bar` in a dashboard element
- **THEN** validation passes — `looker_bar` is a recognized dashboard visualization type

#### Scenario: Dashboard single_value type passes validation
- **WHEN** a `.dashboard.lkml` file contains `type: single_value` in a dashboard element
- **THEN** validation passes — `single_value` is a recognized dashboard visualization type

#### Scenario: Unknown dashboard type fails validation
- **WHEN** a `.dashboard.lkml` file contains `type: looker_invalid_viz` in a dashboard element
- **THEN** validation fails with "Unknown LookML type: 'looker_invalid_viz'"
