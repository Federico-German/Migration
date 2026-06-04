## MODIFIED Requirements

### Requirement: Use OpenAI via LangChain ChatModel

The system SHALL use `langchain-openai` `ChatOpenAI` as the LLM interface, replacing direct OpenAI SDK usage. The provider abstraction remains — OpenAI is the only enabled provider for this POC. The model SHALL support tool-calling and structured output via LangChain's `bind_tools()`.

#### Scenario: LLM invoked via LangChain ChatModel
- **WHEN** any phase node calls the LLM
- **THEN** it uses a `ChatOpenAI` model instance with `bind_tools()` for tool-calling

#### Scenario: Non-OpenAI providers rejected at config time
- **WHEN** configuration sets `llm.provider` to anything other than `openai`
- **THEN** configuration loading returns a structured error and the workflow does not start

### Requirement: Read OpenAI API key from environment

The system SHALL read the OpenAI API key from the `OPENAI_API_KEY` environment variable. The key SHALL NOT appear in configuration files, CLI arguments, reports, or reasoning logs.

#### Scenario: Missing API key
- **WHEN** `OPENAI_API_KEY` is unset or empty
- **THEN** the system returns a structured error and exits without making any LLM call

#### Scenario: API key never in outputs
- **WHEN** any output file is generated (reports, reasoning log, LookML)
- **THEN** the value of `OPENAI_API_KEY` does not appear in any file

### Requirement: Default temperature 0

The system SHALL default OpenAI requests to `temperature: 0`.

#### Scenario: Default temperature
- **WHEN** an LLM call is made without an overriding configuration value
- **THEN** the underlying ChatOpenAI instance uses `temperature=0`

### Requirement: Redact sensitive metadata before any LLM request

The system SHALL strip API keys, database passwords, connection strings, server hostnames, and user identifiers from any context sent to the LLM. This applies to both tool inputs and message content.

#### Scenario: Sensitive fields removed from LLM context
- **WHEN** workbook inventory containing server hostnames or connection strings is included in LLM context
- **THEN** those fields are redacted before the LLM sees them

### Requirement: Malformed output fallback

The system SHALL treat malformed or unparseable LLM responses as `needs_human_review` decisions with a warning.

#### Scenario: Unparseable LLM response
- **WHEN** the LLM returns content that cannot be parsed as the expected format
- **THEN** the system records a warning and treats the affected item as `needs_human_review`

### Requirement: Timeout and retry handling

The system SHALL retry LLM calls with exponential backoff (max 3 retries). On retry exhaustion, the system SHALL record a warning and mark the affected item as `needs_human_review`.

#### Scenario: Retry exhaustion
- **WHEN** an LLM call fails 3 times
- **THEN** a warning is recorded and the affected item is marked `needs_human_review`
