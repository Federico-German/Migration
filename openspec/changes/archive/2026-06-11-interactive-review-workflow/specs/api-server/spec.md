## ADDED Requirements

### Requirement: Review summary endpoint

The system SHALL provide `GET /api/migrations/{id}/review-summary` returning a summary of fields needing human review.

#### Scenario: Review summary for a completed run with flagged fields
- **GIVEN** a completed run `run-abc` with 47 total fields, 41 auto-translated, 6 flagged as `needs_human_review`
- **WHEN** `GET /api/migrations/run-abc/review-summary` is called
- **THEN** the response is `200 OK` with `{ "total_fields": 47, "auto_translated": 41, "needs_review": 6, "review_fields": [...] }`
- **AND** each entry in `review_fields` contains `field` (view-qualified), `confidence`, `reason`, `lookml_type`, and `formula`

#### Scenario: Review summary for a run with no flagged fields
- **GIVEN** a completed run `run-abc` where all fields have `needs_human_review: false`
- **WHEN** `GET /api/migrations/run-abc/review-summary` is called
- **THEN** the response has `needs_review: 0` and `review_fields` is an empty array

#### Scenario: Review summary for non-existent run
- **GIVEN** no run directory exists for `run-zzz`
- **WHEN** `GET /api/migrations/run-zzz/review-summary` is called
- **THEN** the response is `404 Not Found`

### Requirement: Field context endpoint

The system SHALL provide `GET /api/migrations/{id}/fields/{name}/context` returning full field context for the review page.

#### Scenario: Field context includes formula, LookML, and reasoning
- **GIVEN** a completed run with field `order_facts.profit_ratio`
- **WHEN** `GET /api/migrations/run-abc/fields/order_facts.profit_ratio/context` is called
- **THEN** the response contains `name`, `original_name`, `view_name`, `formula`, `sql`, `confidence`, `lookml_type`, `migration_risk`, `reasoning`, `current_lookml` (the auto-generated LookML block for this field), and `needs_human_review`

#### Scenario: Field context for non-existent field
- **GIVEN** a completed run `run-abc`
- **WHEN** `GET /api/migrations/run-abc/fields/nonexistent/context` is called
- **THEN** the response is `404 Not Found`

### Requirement: Accept field endpoint

The system SHALL provide `PUT /api/migrations/{id}/fields/{name}/accept` that stores the user's accepted LookML as a field override.

#### Scenario: Accept stores override
- **WHEN** `PUT /api/migrations/run-abc/fields/order_facts.profit_ratio/accept` is called with `{ "lookml": "measure: profit_ratio { ... }" }`
- **THEN** the response is `200 OK` and `field_overrides.json` contains an entry for that field

#### Scenario: Accept replaces previous override for same field
- **GIVEN** an override already exists for `order_facts.profit_ratio`
- **WHEN** `PUT .../accept` is called with different LookML
- **THEN** the existing override is replaced (not duplicated)

### Requirement: Apply overrides endpoint

The system SHALL provide `POST /api/migrations/{id}/apply-overrides` that patches generated `.lkml` files with accepted overrides.

#### Scenario: Apply overrides patches files
- **GIVEN** `field_overrides.json` contains overrides for 3 fields
- **WHEN** `POST /api/migrations/run-abc/apply-overrides` is called
- **THEN** the corresponding `.lkml` files are updated with the override LookML
- **AND** the response includes `patched_files` (list of modified file paths)

#### Scenario: Apply overrides with no overrides is a no-op
- **GIVEN** `field_overrides.json` does not exist or is empty
- **WHEN** `POST /api/migrations/run-abc/apply-overrides` is called
- **THEN** the response is `200 OK` with `patched_files: []`
