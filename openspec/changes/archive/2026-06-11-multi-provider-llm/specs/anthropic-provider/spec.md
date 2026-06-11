## ADDED Requirements

### Requirement: Anthropic provider support via LangChain ChatAnthropic

The system SHALL support `"anthropic"` as a valid `llm.provider` value. When configured, the LangGraph agent phases SHALL use `ChatAnthropic` from `langchain-anthropic` instead of `ChatOpenAI`.

#### Scenario: Anthropic chat model built when provider is anthropic
- **WHEN** `build_chat_model(provider="anthropic")` is called and `ANTHROPIC_API_KEY` is set
- **THEN** the returned model SHALL be a `ChatAnthropic` instance

#### Scenario: Anthropic model supports tool-calling
- **WHEN** a `ChatAnthropic` model is built via `build_chat_model(provider="anthropic")`
- **THEN** the model SHALL support `bind_tools()` for the ReAct loop (same interface as `ChatOpenAI`)

### Requirement: Read Anthropic API key from environment

The system SHALL read the Anthropic API key from the `ANTHROPIC_API_KEY` environment variable. The key SHALL NOT appear in configuration files, CLI arguments, reports, or reasoning logs.

#### Scenario: Missing Anthropic API key
- **WHEN** `llm.provider` is `"anthropic"` and `ANTHROPIC_API_KEY` is unset or empty
- **THEN** the system SHALL raise `MissingAPIKeyError` with a message referencing `ANTHROPIC_API_KEY`

#### Scenario: Anthropic API key never in outputs
- **WHEN** any output file is generated while using the Anthropic provider
- **THEN** the value of `ANTHROPIC_API_KEY` SHALL NOT appear in any file

### Requirement: Default Anthropic model

The system SHALL default to `claude-sonnet-4-20250514` when `llm.provider` is `"anthropic"` and no explicit `llm.model` is set.

#### Scenario: Default model for Anthropic
- **WHEN** config has `llm.provider: anthropic` and `llm.model` is not specified
- **THEN** the chat model SHALL use `claude-sonnet-4-20250514`

#### Scenario: Explicit model override for Anthropic
- **WHEN** config has `llm.provider: anthropic` and `llm.model: claude-sonnet-4-20250514`
- **THEN** the chat model SHALL use `claude-sonnet-4-20250514`

### Requirement: langchain-anthropic dependency

The project SHALL include `langchain-anthropic>=0.3` in `pyproject.toml` dependencies.

#### Scenario: Dependency present
- **WHEN** the project dependencies are inspected
- **THEN** `langchain-anthropic>=0.3` SHALL be listed
