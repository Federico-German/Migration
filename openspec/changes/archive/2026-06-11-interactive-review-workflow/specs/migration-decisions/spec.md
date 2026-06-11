## ADDED Requirements

### Requirement: Persist field overrides to disk

The system SHALL persist accepted field LookML overrides to `{run_dir}/field_overrides.json` as an array of override entries.

#### Scenario: First override creates the file
- **GIVEN** no `field_overrides.json` exists for run `run-abc`
- **WHEN** a field override is accepted for `order_facts.profit_ratio`
- **THEN** `field_overrides.json` is created containing one entry with `field`, `view`, `lookml`, and `accepted_at` (ISO timestamp)

#### Scenario: Subsequent override appends to file
- **GIVEN** `field_overrides.json` already contains 2 entries
- **WHEN** a third field override is accepted
- **THEN** the file contains 3 entries

#### Scenario: Override for same field replaces existing entry
- **GIVEN** `field_overrides.json` contains an entry for `order_facts.profit_ratio`
- **WHEN** a new override is accepted for the same field
- **THEN** the file contains exactly one entry for `order_facts.profit_ratio` with the updated LookML and timestamp

### Requirement: Apply overrides merges human LookML into generated artifacts

The system SHALL provide an `apply_overrides()` function that reads `field_overrides.json` and patches the corresponding `.lkml` files by replacing the auto-generated field blocks with the human-accepted LookML.

#### Scenario: Override replaces field block in .lkml file
- **GIVEN** `lookml/views/order_facts.view.lkml` contains an auto-generated `measure: profit_ratio { ... }` block
- **AND** `field_overrides.json` has an override for `order_facts.profit_ratio` with different LookML
- **WHEN** `apply_overrides(run_dir)` is called
- **THEN** the `measure: profit_ratio` block in the `.lkml` file is replaced with the override LookML

#### Scenario: Fields without overrides are unchanged
- **GIVEN** `lookml/views/order_facts.view.lkml` contains 10 fields, 1 of which has an override
- **WHEN** `apply_overrides(run_dir)` is called
- **THEN** the other 9 fields remain exactly as auto-generated

#### Scenario: Apply overrides with empty overrides file is a no-op
- **GIVEN** `field_overrides.json` is empty or does not exist
- **WHEN** `apply_overrides(run_dir)` is called
- **THEN** no `.lkml` files are modified
