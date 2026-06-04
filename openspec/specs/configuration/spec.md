## ADDED Requirements

### Requirement: Load YAML configuration with documented defaults

The system SHALL load configuration from a YAML file when `--config <path>` is supplied, and SHALL apply documented defaults for any unspecified value.

The documented defaults include: `mode: auto`, `target: lookml`, `confidence_threshold: 0.75`, `naming.case: snake_case`, `naming.preserve_labels: true`, `defaults.unsupported_behavior: document_only`, `defaults.ambiguous_field_behavior: mark_needs_review`, `defaults.divide_by_zero_behavior: nullif`, `lookml.model_name: migrated`, `lookml.connection_name: placeholder_connection`, `llm.provider: openai`, `llm.model: gpt-4.1`, `llm.temperature: 0`, `llm.max_retries: 3`, `llm.timeout_seconds: 60`.

#### Scenario: Defaults applied when no config supplied
- **WHEN** the CLI runs without `--config`
- **THEN** all configuration values match the documented defaults

#### Scenario: Config values override defaults
- **WHEN** a YAML config supplies a subset of values
- **THEN** those values override the corresponding defaults and unspecified values still fall back to defaults

### Requirement: Reject invalid configuration with structured errors

The system SHALL validate configuration values and SHALL return a structured error for invalid types, out-of-range values, or unknown keys.

#### Scenario: Invalid type rejected
- **WHEN** a YAML config sets `confidence_threshold: "high"` (string, not number)
- **THEN** configuration loading returns a structured error referencing the offending key and expected type

#### Scenario: Out-of-range value rejected
- **WHEN** `confidence_threshold` is not in `[0.0, 1.0]`
- **THEN** configuration loading returns a structured error

#### Scenario: Unknown LLM provider rejected
- **WHEN** `llm.provider` is set to any value other than `openai`
- **THEN** configuration loading returns a structured error stating that only `openai` is accepted for this POC

### Requirement: Validate OpenAI credentials when LLM features are required

The system SHALL fail configuration validation when LLM features are required for the requested run AND `OPENAI_API_KEY` is unset.

#### Scenario: Missing API key while requiring LLM
- **WHEN** the run requires LLM features (e.g., classification escalation enabled) AND `OPENAI_API_KEY` is unset
- **THEN** configuration validation returns a structured `MissingCredentialsError` and the workflow does not start

#### Scenario: API key not required for deterministic-only runs
- **WHEN** the run is fully deterministic (LLM features not required)
- **THEN** configuration validation succeeds without `OPENAI_API_KEY` being set

### Requirement: Configuration loading is deterministic and LLM-free

The system SHALL produce identical configuration objects for identical input files and SHALL NOT call OpenAI during configuration loading.

#### Scenario: No LLM calls during config loading
- **WHEN** configuration loads
- **THEN** no OpenAI provider method is invoked
