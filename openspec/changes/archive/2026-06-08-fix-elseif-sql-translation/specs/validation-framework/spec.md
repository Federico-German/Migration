## MODIFIED Requirements

### Requirement: LookML syntax sanity check

**Change**: Add detection of Tableau-specific keywords in `sql:` blocks within generated LookML.

#### Scenario: ELSEIF keyword in sql block fails validation
- **WHEN** a generated `.lkml` file contains a dimension or measure block whose `sql:` expression includes the keyword `ELSEIF`
- **THEN** validation fails with a message identifying the block name and the invalid keyword

#### Scenario: Valid CASE WHEN in sql block passes validation
- **WHEN** a generated `.lkml` file contains a block whose `sql:` expression uses `CASE WHEN ... WHEN ... ELSE ... END` (no ELSEIF)
- **THEN** the Tableau-keyword check passes

#### Scenario: ELSEIF in description does not fail validation
- **WHEN** a generated `.lkml` file contains the string `ELSEIF` only inside a `description:` field (not in `sql:`)
- **THEN** validation passes — only `sql:` expressions are checked for invalid keywords
