## ADDED Requirements

### Requirement: Detect primary key candidate per view

The system SHALL scan all fields in a view and select at most one field as `primary_key: True` using deterministic heuristics based on field name, role, and datatype.

#### Scenario: Field named "id" is detected as primary key
- **WHEN** a view contains a dimension field named `id` with datatype `integer` or `string`
- **THEN** that field has `primary_key` set to `True`

#### Scenario: Field ending with "_id" is detected as primary key
- **WHEN** a view contains a dimension field whose name ends with `_id` (e.g. `order_id`, `customer_id`) and no field is named exactly `id`
- **THEN** the shortest-named `*_id` dimension is selected as primary key

#### Scenario: Fields named "*_key", "pk", "record_id", "unique_id" are candidates
- **WHEN** a view contains dimension fields matching these patterns but no `id` or `*_id` field
- **THEN** the best-matching field is selected as primary key

#### Scenario: At most one primary key per view
- **WHEN** multiple fields match primary key heuristics
- **THEN** exactly one field is selected (highest score, then shortest name as tiebreaker)

#### Scenario: No candidate found
- **WHEN** no field in a view matches any primary key heuristic
- **THEN** no field has `primary_key` set to `True`

#### Scenario: Only dimensions are considered
- **WHEN** a field named `order_id` has role `measure`
- **THEN** it is NOT selected as primary key

#### Scenario: LLM can override the heuristic
- **WHEN** the LLM analyze phase sets a different field as `primary_key: True`
- **THEN** the LLM's choice takes precedence over the deterministic heuristic
