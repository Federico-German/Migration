## 1. Dependencies

- [x] 1.1 Add `langchain-anthropic>=0.3` to `pyproject.toml` dependencies

## 2. Configuration (Red → Green)

- [x] 2.1 Write tests: `llm.provider: "anthropic"` accepted by `load_config()`, unknown providers still rejected — `tests/unit/test_config.py`
- [x] 2.2 Write tests: `validate_credentials(requires_llm=True)` checks `ANTHROPIC_API_KEY` when provider is `"anthropic"`, checks `OPENAI_API_KEY` when provider is `"openai"` — `tests/unit/test_config.py`
- [x] 2.3 Write test: per-provider default model — `provider: anthropic` without explicit model resolves to `claude-sonnet-4-20250514`; `provider: openai` resolves to `gpt-4.1` — `tests/unit/test_config.py`
- [x] 2.4 Implement: update `LLMConfig._validate_provider` to accept `"openai"` and `"anthropic"` — `src/tableau_migrate/config.py`
- [x] 2.5 Implement: add `_PROVIDER_DEFAULTS` dict and per-provider model resolution in `LLMConfig` — `src/tableau_migrate/config.py`
- [x] 2.6 Implement: update `validate_credentials()` to check the correct env var per provider — `src/tableau_migrate/config.py`

## 3. Agent LLM Dispatch (Red → Green)

- [x] 3.1 Write tests: `build_chat_model(provider="openai")` returns `ChatOpenAI`, `build_chat_model(provider="anthropic")` returns `ChatAnthropic` — `tests/unit/test_agent_llm.py`
- [x] 3.2 Write test: `build_chat_model(provider="anthropic")` raises `MissingAPIKeyError` when `ANTHROPIC_API_KEY` is unset — `tests/unit/test_agent_llm.py`
- [x] 3.3 Write test: default provider is `"openai"` (backward compat) — `tests/unit/test_agent_llm.py`
- [x] 3.4 Implement: add `provider` parameter to `build_chat_model()` with `"openai"` / `"anthropic"` dispatch — `src/tableau_migrate/agent/llm.py`

## 4. Provider Factory Forward Compat

- [x] 4.1 Write test: `get_llm_provider("anthropic", ...)` raises `NotImplementedError` (not `ValueError`) — `tests/unit/test_llm_provider.py`
- [x] 4.2 Implement: update `get_llm_provider()` to raise `NotImplementedError` for `"anthropic"` instead of `ValueError` — `src/tableau_migrate/llm/provider.py`

## 5. Pipeline Integration

- [x] 5.1 Write test: `phases.py` analyze/generate pass provider and model from config to `build_chat_model()` — `tests/unit/test_phases_llm_dispatch.py`
- [x] 5.2 Implement: update `phases.py` fallback calls to pass provider/model from `state["config"]` to `build_chat_model()` — `src/tableau_migrate/agent/phases.py`

## 6. Verification

- [x] 6.1 Run full unit test suite — confirm no regressions
- [ ] 6.2 Smoke test: run a migration with `llm.provider: anthropic` using `ANTHROPIC_API_KEY` from env
