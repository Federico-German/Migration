## MODIFIED Requirements

### Requirement: Use LangChain ChatModel with provider dispatch

The system SHALL use `langchain-openai` `ChatOpenAI` or `langchain-anthropic` `ChatAnthropic` as the LLM interface, dispatched by the configured `llm.provider`. The model SHALL support tool-calling and structured output via LangChain's `bind_tools()`.

#### Scenario: LLM invoked via LangChain ChatOpenAI for OpenAI provider
- **WHEN** any phase node calls the LLM and `llm.provider` is `"openai"`
- **THEN** it SHALL use a `ChatOpenAI` model instance

#### Scenario: LLM invoked via LangChain ChatAnthropic for Anthropic provider
- **WHEN** any phase node calls the LLM and `llm.provider` is `"anthropic"`
- **THEN** it SHALL use a `ChatAnthropic` model instance

#### Scenario: Non-supported providers rejected at config time
- **WHEN** configuration sets `llm.provider` to anything other than `"openai"` or `"anthropic"`
- **THEN** configuration loading returns a structured error and the workflow does not start

### Requirement: Read provider-appropriate API key from environment

The system SHALL read the API key from the environment variable appropriate to the configured provider (`OPENAI_API_KEY` for OpenAI, `ANTHROPIC_API_KEY` for Anthropic). The key SHALL NOT appear in configuration files, CLI arguments, reports, or reasoning logs.

#### Scenario: Missing API key for configured provider
- **WHEN** the provider-appropriate API key environment variable is unset or empty
- **THEN** the system SHALL raise a structured error and exit without making any LLM call

#### Scenario: API key never in outputs
- **WHEN** any output file is generated (reports, reasoning log, LookML)
- **THEN** the value of the provider API key does not appear in any file
