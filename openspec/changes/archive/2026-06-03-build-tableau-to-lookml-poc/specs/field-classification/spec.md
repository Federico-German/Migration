## ADDED Requirements

### Requirement: Classify fields into migration categories

The system SHALL classify every field into exactly one of the following categories: `dimension`, `measure`, `date_dimension_group`, `calculated_dimension`, `calculated_measure`, `parameter`, `filter`, `unsupported`, or `needs_human_review`.

#### Scenario: Numeric aggregated field is classified as measure
- **WHEN** a numeric field has an aggregation role (e.g., `SUM`, `AVG`)
- **THEN** the classification result is `measure`

#### Scenario: String field is classified as dimension
- **WHEN** a non-aggregated string field is encountered
- **THEN** the classification result is `dimension`

#### Scenario: Date field is classified as date dimension group
- **WHEN** a non-aggregated date or datetime field is encountered
- **THEN** the classification result is `date_dimension_group`

#### Scenario: Tableau parameter is classified as parameter
- **WHEN** an object is identified as a Tableau parameter
- **THEN** the classification result is `parameter`

#### Scenario: Unsupported or ambiguous calculation
- **WHEN** a calculated field cannot be classified deterministically and exceeds the supported subset
- **THEN** the classification result is `unsupported` or `needs_human_review`, depending on whether the construct has any safe migration path

### Requirement: Every classification records confidence and reason

The system SHALL attach a numeric confidence score in `[0.0, 1.0]` and a short reason string to every classification result.

#### Scenario: Confidence and reason present
- **WHEN** any field is classified
- **THEN** the classification result includes both a `confidence` value in `[0.0, 1.0]` and a non-empty `reason` string

### Requirement: Deterministic-first classification

The system SHALL apply deterministic classification rules before considering any LLM call, and SHALL NOT invoke OpenAI when deterministic rules produce a definitive classification.

#### Scenario: Deterministic path does not call OpenAI
- **WHEN** a field is classified using only deterministic rules
- **THEN** no OpenAI provider method is invoked for that classification

#### Scenario: Ambiguous case may use OpenAI when LLM features are enabled
- **WHEN** deterministic rules cannot produce a definitive classification AND LLM features are enabled in config
- **THEN** OpenAI may be invoked to suggest a category, and the resulting `MigrationDecision` records `provider`, `model`, confidence, reason, and `human_review_recommended`

#### Scenario: Ambiguous case without LLM enabled
- **WHEN** deterministic rules cannot produce a definitive classification AND LLM features are disabled
- **THEN** the field is classified as `needs_human_review` and no OpenAI call is made
