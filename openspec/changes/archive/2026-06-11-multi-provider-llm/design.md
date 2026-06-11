## Context

The LangGraph migration agent uses LangChain's `ChatOpenAI` as its sole LLM backend. The active LLM path is:

```
pipeline.py → run_pipeline()
  → phases.py (analyze / generate)
    → state["config"]["llm"] or build_chat_model()
      → ChatOpenAI(model="gpt-4.1", api_key=OPENAI_API_KEY)
```

There is also a dead/scaffolded `llm/provider.py` with `OpenAIProvider` and `get_llm_provider()` factory. This path is never wired in production — `_llm_provider = None` across all modules and `get_llm_provider()` is never imported by production code. It exists for future use.

Configuration in `config.py` has `LLMConfig` with a `_validate_provider` that rejects anything except `"openai"`. `validate_credentials()` only checks `OPENAI_API_KEY`.

## Goals / Non-Goals

**Goals:**
- Allow users to select `"anthropic"` as `llm.provider` in config.yaml
- `build_chat_model()` dispatches to `ChatAnthropic` or `ChatOpenAI` based on provider
- Sensible per-provider model defaults (`gpt-4.1` / `claude-sonnet-4-20250514`)
- Credential validation checks the correct env var per provider
- Forward-compatible update to `llm/provider.py` factory

**Non-Goals:**
- Wiring the `_llm_provider` sentinel path — remains `None` in production
- Building a custom `AnthropicProvider` class in `llm/provider.py` — not needed since classification doesn't use it
- Supporting providers beyond OpenAI and Anthropic
- UI changes for provider selection (config.yaml only for now)

## Decisions

### 1. Provider dispatch in `build_chat_model()` — simple if/else

**Decision:** Add a `provider` parameter to `build_chat_model()`. If `"anthropic"`, import and return `ChatAnthropic` from `langchain-anthropic`. If `"openai"`, use existing `ChatOpenAI`.

**Alternatives considered:**
- *Registry/plugin pattern*: Overkill for 2 providers. Revisit if we add a 3rd.
- *Abstract base class*: LangChain already provides the `BaseChatModel` interface. No need to wrap it.

**Data flow after change:**

```
build_chat_model(provider="openai"|"anthropic", model_name=..., ...)
  │
  ├── provider == "openai"
  │     → os.environ["OPENAI_API_KEY"]
  │     → ChatOpenAI(model=model_name, temperature=0, api_key=...)
  │
  └── provider == "anthropic"
        → os.environ["ANTHROPIC_API_KEY"]
        → ChatAnthropic(model=model_name, temperature=0, api_key=...)
```

### 2. Per-provider default models via `_PROVIDER_DEFAULTS` dict

**Decision:** Add a `_PROVIDER_DEFAULTS` dict in `config.py`:

```python
_PROVIDER_DEFAULTS = {
    "openai": "gpt-4.1",
    "anthropic": "claude-sonnet-4-20250514",
}
```

When `llm.model` is not explicitly set in config.yaml, the default is looked up by provider. The existing `_DEFAULTS["llm"]["model"]` becomes `None` (meaning "use provider default").

**Rationale:** Avoids the foot-gun of `provider: anthropic` + `model: gpt-4.1` when the user only changes provider without also changing model.

### 3. Credential validation — provider-keyed env var lookup

**Decision:** `validate_credentials()` checks `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` based on `self.provider`. The error message references the correct env var.

### 4. `MissingAPIKeyError` in `agent/llm.py` — generalize name

**Decision:** Rename `MissingAPIKeyError` to keep it but generalize the error message to include which env var is expected. The class name stays (it's accurate — it's about a missing API key regardless of provider).

### 5. Forward-compat update to `llm/provider.py`

**Decision:** Update `get_llm_provider()` to not raise on `"anthropic"` — instead raise `NotImplementedError("AnthropicProvider not yet implemented")`. This unblocks future work without creating dead implementation code.

## Risks / Trade-offs

- **LangChain version compatibility** → Pin `langchain-anthropic>=0.3` to match `langchain-openai>=0.3`. Both use `langchain-core` as a shared dependency.
- **Tool-calling parity** → `ChatAnthropic` supports `bind_tools()` via the same LangChain interface. The ReAct loop in `phases.py` should work without changes. Risk: edge cases in tool-call format differences. Mitigation: integration test with real Anthropic key.
- **Model name drift** → Anthropic model names change (e.g., `claude-sonnet-4-20250514`). Mitigation: the default is just a default; users can override via `llm.model` in config.
- **No fallback/retry across providers** → If Anthropic fails, we don't fall back to OpenAI. This is intentional — explicit provider selection, no surprises.
