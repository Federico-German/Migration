## ADDED Requirements

### Requirement: Parallel batched description generation
The system SHALL generate business-intent descriptions for all undescribed fields in the semantic model using parallel batched LLM calls with structured output, after the ReAct enrichment loop completes.

#### Scenario: Undescribed fields receive descriptions
- **WHEN** the ReAct loop completes and the semantic model contains fields with `description: None`
- **THEN** the system batches those fields and calls the LLM with structured output to generate one-line business-intent descriptions for each

#### Scenario: ReAct descriptions are preserved
- **WHEN** the ReAct loop has already set a description on a field
- **THEN** the description enrichment pass SHALL NOT overwrite it

#### Scenario: All undescribed fields are zero, pass is skipped
- **WHEN** the ReAct loop has already described every field (no `description: None` remaining)
- **THEN** the description enrichment pass SHALL be skipped entirely (zero LLM calls)

#### Scenario: Batches are sent in parallel
- **WHEN** there are more undescribed fields than the batch size
- **THEN** the system SHALL send multiple batches concurrently using `llm.with_structured_output().batch()` with a configurable `max_concurrency` (default 5)

#### Scenario: Batch size is configurable
- **WHEN** the description enrichment pass runs
- **THEN** the batch size SHALL default to 50 fields per batch and be configurable via function parameter

### Requirement: Structured output schema for descriptions
The system SHALL use a lightweight Pydantic schema (`FieldDescription` and `DescriptionBatch`) for the structured output call, containing only the field name and generated description.

#### Scenario: FieldDescription schema
- **WHEN** the LLM generates a description for a field
- **THEN** the response SHALL conform to `FieldDescription(name: str, description: str)`

#### Scenario: DescriptionBatch schema
- **WHEN** the LLM processes a batch of fields
- **THEN** the response SHALL conform to `DescriptionBatch(descriptions: list[FieldDescription])`

### Requirement: Slim field payload for description input
The system SHALL send only semantically relevant field attributes to the LLM for description generation: `name`, `original_name`, `lookml_type`, `datatype`, `sql`, and `formula`.

#### Scenario: Irrelevant attributes excluded
- **WHEN** a field is prepared for description enrichment
- **THEN** the input payload SHALL NOT include `confidence`, `hidden`, `timeframes`, `measure_type`, `primary_key`, `value_format_name`, `needs_human_review`, or `migration_risk`

#### Scenario: Datasource name included for context
- **WHEN** a batch is sent to the LLM
- **THEN** the user message SHALL include the datasource name so the LLM can generate domain-appropriate descriptions

### Requirement: Description enrichment token tracking
The system SHALL track token usage from the description enrichment pass separately and include it in the reasoning record.

#### Scenario: Token usage recorded
- **WHEN** the description enrichment pass completes
- **THEN** the total input and output tokens consumed across all batches SHALL be recorded in the reasoning record

#### Scenario: Coverage ratio logged
- **WHEN** the description enrichment pass completes
- **THEN** the ratio of fields with descriptions to total fields SHALL be logged (e.g., "332/336 fields described")

### Requirement: Graceful degradation
The system SHALL handle partial or failed description enrichment gracefully, without blocking pipeline completion.

#### Scenario: LLM returns fewer descriptions than fields in batch
- **WHEN** the LLM response contains fewer descriptions than fields sent
- **THEN** the missing fields remain with `description: None` and the system continues

#### Scenario: Entire description pass fails
- **WHEN** the LLM call raises an exception for all batches
- **THEN** the system logs the error and proceeds with the semantic model as-is (descriptions from ReAct loop only)

#### Scenario: Individual batch failure
- **WHEN** one batch fails but others succeed
- **THEN** the successful descriptions are merged and the failed batch's fields remain undescribed
