## ADDED Requirements

### Requirement: Use OpenAI behind a provider abstraction

The system SHALL expose all LLM interactions through a provider abstraction whose only enabled implementation for this POC is OpenAI.

#### Scenario: Provider abstraction is the single entry point
- **WHEN** any module invokes an LLM
- **THEN** it does so through the `LLMProvider` abstraction, and the concrete provider returned by configuration is `OpenAIProvider`

#### Scenario: Non-OpenAI providers are rejected at config time
- **WHEN** configuration sets `llm.provider` to anything other than `openai`
- **THEN** configuration loading returns a structured error and the workflow does not start

### Requirement: Read OpenAI API key from environment

The system SHALL read the OpenAI API key from the `OPENAI_API_KEY` environment variable, and SHALL NOT accept the API key from configuration files, CLI arguments, or reports.

#### Scenario: Missing API key with LLM features enabled
- **WHEN** LLM features are required for a run AND `OPENAI_API_KEY` is unset or empty
- **THEN** the system returns a structured `MissingCredentialsError` and exits without making any LLM call

#### Scenario: Deterministic-only run requires no API key
- **WHEN** a run is fully deterministic (no LLM features required)
- **THEN** the workflow succeeds without `OPENAI_API_KEY` being set

#### Scenario: API key is never written to outputs
- **WHEN** any report, audit record, or workflow state file is generated
- **THEN** the value of `OPENAI_API_KEY` does not appear in any output file

### Requirement: Default temperature 0

The system SHALL default OpenAI requests to `temperature: 0` and SHALL only override on explicit configuration.

#### Scenario: Default temperature
- **WHEN** an LLM call is made without an overriding configuration value
- **THEN** the underlying OpenAI request uses `temperature: 0`

### Requirement: Redact sensitive metadata before any LLM request

The system SHALL strip API keys, database passwords, connection strings, server hostnames, and user identifiers from any context object before it is serialized to the LLM.

#### Scenario: Sensitive fields are removed before sending
- **WHEN** a context object containing a known-sensitive field is prepared for an LLM call
- **THEN** the field is removed from the serialized payload, and unit tests verify that the sensitive value does not appear in the recorded prompt

#### Scenario: Allowlist for fields permitted in prompts
- **WHEN** a prompt is constructed
- **THEN** only fields from a documented allowlist for that call type are included; unknown fields are dropped

### Requirement: Record an LLM audit record for every call

The system SHALL record an audit record for every LLM call containing at minimum: `provider`, `model`, `input_summary`, `output_summary`, `decision`, `confidence`, `reason`, and `human_review_recommended`.

#### Scenario: Audit record per call
- **WHEN** any LLM call completes (success or fallback)
- **THEN** a corresponding entry is appended to `llm/llm_audit_log.json` with all required fields

#### Scenario: Audit record contains no secrets
- **WHEN** an audit record is written
- **THEN** the `input_summary` and `output_summary` strings contain no API keys, passwords, connection strings, or other redacted fields

### Requirement: Malformed LLM output falls back to needs_human_review

The system SHALL fall back to a `needs_human_review` outcome when an LLM response cannot be parsed against the expected schema, and SHALL record a warning.

#### Scenario: Unparseable LLM response
- **WHEN** an LLM response fails schema validation
- **THEN** the affected item's decision becomes `needs_human_review`, a warning is recorded, and no LookML is emitted for the item solely on the basis of the LLM suggestion

### Requirement: Timeout and retry behavior

The system SHALL apply bounded retries (default `max_retries: 3`) with a configured `timeout_seconds` per request, and on retry exhaustion SHALL record a warning and mark the affected item as `needs_human_review`.

#### Scenario: Request times out
- **WHEN** an LLM request exceeds the configured timeout
- **THEN** the system retries up to `max_retries` times with exponential backoff

#### Scenario: Retries exhausted
- **WHEN** all retry attempts fail
- **THEN** the system records a warning, marks the affected item as `needs_human_review`, and continues the workflow

### Requirement: LLM output is never authoritative

The system SHALL treat all LLM output as a suggestion that requires either deterministic validation or human review before influencing emitted LookML.

#### Scenario: Validated SQL candidate from LLM
- **WHEN** an LLM-suggested SQL candidate passes deterministic syntax validation against the supported subset
- **THEN** the candidate may be emitted as part of a LookML measure, and the decision log records the LLM provenance

#### Scenario: Unvalidated or unsupported LLM candidate
- **WHEN** an LLM suggestion fails validation or maps to an unsupported construct
- **THEN** the candidate is recorded for review only, no LookML is emitted, and the item is marked `needs_human_review`
