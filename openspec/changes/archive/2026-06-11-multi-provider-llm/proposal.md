## Why

The system is hardcoded to OpenAI (`gpt-4.1`) as the sole LLM provider. The config validator rejects any provider other than `"openai"`, and the LangGraph agent module only knows how to build `ChatOpenAI` instances. Users should be able to choose between OpenAI and Anthropic (Claude) — Claude excels at certain Tableau translation patterns, and provider flexibility lets users A/B test quality and cost.

## What Changes

- Accept `"anthropic"` as a valid `llm.provider` in configuration (alongside `"openai"`).
- Dispatch to `ChatAnthropic` (from `langchain-anthropic`) when provider is `"anthropic"` in `agent/llm.py`.
- Default model per provider: `gpt-4.1` for OpenAI, `claude-sonnet-4-20250514` for Anthropic.
- Credential validation checks `ANTHROPIC_API_KEY` when provider is `"anthropic"`.
- Add `langchain-anthropic` as a dependency.
- Update the scaffolded (currently dead) `llm/provider.py` factory to accept `"anthropic"` for forward compatibility — no new `AnthropicProvider` class needed since the classification sentinel path is unwired.

## Non-goals

- Replacing the LangChain abstraction with a custom provider layer — LangChain already normalises the chat model interface.
- Supporting providers beyond OpenAI and Anthropic (e.g., Google, Mistral) — can be added later with the same pattern.
- Wiring the `_llm_provider` sentinel path in classification/calculations/validation — that's a separate concern and those sentinels remain `None` in production today.

## Capabilities

### New Capabilities
- `anthropic-provider`: Support for Anthropic Claude models as an alternative LLM backend via `langchain-anthropic`, including provider-aware config validation and credential checking.

### Modified Capabilities
- `configuration`: Extend `llm.provider` validation to accept `"anthropic"`, add per-provider default model, and check `ANTHROPIC_API_KEY` when provider is `"anthropic"`.
- `llm-provider`: Extend the LangChain chat model builder to dispatch between `ChatOpenAI` and `ChatAnthropic` based on configured provider.

## Impact

- **Config**: `config.py` — `LLMConfig._validate_provider`, `validate_credentials`, `_DEFAULTS`
- **Agent LLM**: `agent/llm.py` — `build_chat_model()` gains provider dispatch
- **Provider factory**: `llm/provider.py` — `get_llm_provider()` accepts `"anthropic"` (forward compat)
- **Dependencies**: `pyproject.toml` — add `langchain-anthropic>=0.3`
- **Tests**: `test_config.py`, `test_llm_provider.py`, `test_agent_llm.py` — update/add provider tests
