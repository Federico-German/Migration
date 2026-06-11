## MODIFIED Requirements

### Requirement: Reject invalid configuration with structured errors

The system SHALL validate configuration values and SHALL return a structured error for invalid types, out-of-range values, or unknown keys.

#### Scenario: Invalid type rejected
- **WHEN** a YAML config sets `confidence_threshold: "high"` (string, not number)
- **THEN** configuration loading returns a structured error referencing the offending key and expected type

#### Scenario: Out-of-range value rejected
- **WHEN** `confidence_threshold` is not in `[0.0, 1.0]`
- **THEN** configuration loading returns a structured error

#### Scenario: Unknown LLM provider rejected
- **WHEN** `llm.provider` is set to any value other than `"openai"` or `"anthropic"`
- **THEN** configuration loading SHALL return a structured error stating that only `"openai"` and `"anthropic"` are accepted

### Requirement: Validate LLM credentials when LLM features are required

The system SHALL fail configuration validation when LLM features are required for the requested run AND the provider-appropriate API key environment variable is unset.

#### Scenario: Missing OpenAI API key while requiring LLM with OpenAI provider
- **WHEN** the run requires LLM features AND `llm.provider` is `"openai"` AND `OPENAI_API_KEY` is unset
- **THEN** configuration validation SHALL return a structured `MissingCredentialsError` referencing `OPENAI_API_KEY`

#### Scenario: Missing Anthropic API key while requiring LLM with Anthropic provider
- **WHEN** the run requires LLM features AND `llm.provider` is `"anthropic"` AND `ANTHROPIC_API_KEY` is unset
- **THEN** configuration validation SHALL return a structured `MissingCredentialsError` referencing `ANTHROPIC_API_KEY`

#### Scenario: API key not required for deterministic-only runs
- **WHEN** the run is fully deterministic (LLM features not required)
- **THEN** configuration validation succeeds without any API key being set

### Requirement: Per-provider default model

The system SHALL use a provider-specific default model when `llm.model` is not explicitly set in configuration. OpenAI defaults to `gpt-4.1`. Anthropic defaults to `claude-sonnet-4-20250514`.

#### Scenario: Default model for OpenAI provider
- **WHEN** config has `llm.provider: openai` and `llm.model` is not specified
- **THEN** the effective model SHALL be `gpt-4.1`

#### Scenario: Default model for Anthropic provider
- **WHEN** config has `llm.provider: anthropic` and `llm.model` is not specified
- **THEN** the effective model SHALL be `claude-sonnet-4-20250514`

#### Scenario: Explicit model overrides provider default
- **WHEN** config has `llm.provider: openai` and `llm.model: gpt-4o`
- **THEN** the effective model SHALL be `gpt-4o`
