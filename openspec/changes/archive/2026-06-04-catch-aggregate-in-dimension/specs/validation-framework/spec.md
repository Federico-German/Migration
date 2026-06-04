## MODIFIED Requirements

### Requirement: LookML syntax sanity check

The system SHALL parse each generated `.lkml` file for basic syntax sanity (block balance, identifier validity, required parameters present) and SHALL fail validation when a file does not parse. Additionally, the system SHALL detect aggregate function calls (`SUM`, `COUNT`, `AVG`, `MIN`, `MAX`, `COUNT_DISTINCT`) inside `dimension:` blocks and report them as errors.

#### Scenario: Malformed LookML fails validation
- **WHEN** a generated `.lkml` file does not pass the syntax-sanity parser
- **THEN** validation fails and the report references the file and the failure location

#### Scenario: Aggregate function in dimension block fails validation
- **WHEN** a generated `.lkml` file contains a `dimension:` block whose `sql:` line includes `SUM(`, `COUNT(`, `AVG(`, `MIN(`, or `MAX(`
- **THEN** validation fails with a message identifying the dimension name and the aggregate function found

#### Scenario: Aggregate function in measure block passes validation
- **WHEN** a generated `.lkml` file contains a `measure:` block whose `sql:` line includes aggregate functions
- **THEN** validation passes (aggregates in measures are valid LookML)
