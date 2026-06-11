"""Tests for agent LLM module — LangChain ChatOpenAI setup (Task 9)."""
import pytest

from tableau_migrate.agent.llm import (
    build_chat_model,
    MissingAPIKeyError,
)


class TestChatOpenAIIntegration:
    """ChatOpenAI model construction and defaults."""

    def test_build_chat_model_returns_chat_openai(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
        from langchain_openai import ChatOpenAI
        model = build_chat_model()
        assert isinstance(model, ChatOpenAI)

    def test_default_temperature_is_zero(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
        model = build_chat_model()
        assert model.temperature == 0

    def test_explicit_model_name_is_set(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
        model = build_chat_model(model_name="gpt-4o")
        assert model.model_name == "gpt-4o"

    def test_default_model_name_is_set(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
        model = build_chat_model()
        assert model.model_name is not None
        assert len(model.model_name) > 0

    def test_bind_tools_returns_runnable(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
        model = build_chat_model()
        from langchain_core.tools import tool

        @tool
        def dummy_tool(x: str) -> str:
            """A dummy tool."""
            return x

        bound = model.bind_tools([dummy_tool])
        assert bound is not None


class TestAPIKeyFromEnvironment:
    """API key must come from env var, never hardcoded."""

    def test_missing_api_key_raises_error(self, monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        with pytest.raises(MissingAPIKeyError):
            build_chat_model()

    def test_empty_api_key_raises_error(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "")
        with pytest.raises(MissingAPIKeyError):
            build_chat_model()

    def test_api_key_read_from_env(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-env-key")
        from langchain_openai import ChatOpenAI
        model = build_chat_model()
        assert isinstance(model, ChatOpenAI)

    def test_api_key_not_in_model_repr(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-should-not-appear")
        model = build_chat_model()
        repr_str = repr(model)
        assert "sk-should-not-appear" not in repr_str


class TestAnthropicProviderDispatch:
    """build_chat_model dispatches to ChatAnthropic when provider='anthropic'."""

    def test_build_chat_model_anthropic_returns_chat_anthropic(self, monkeypatch):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
        from langchain_anthropic import ChatAnthropic
        model = build_chat_model(provider="anthropic")
        assert isinstance(model, ChatAnthropic)

    def test_build_chat_model_openai_still_returns_chat_openai(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
        from langchain_openai import ChatOpenAI
        model = build_chat_model(provider="openai")
        assert isinstance(model, ChatOpenAI)

    def test_default_provider_is_openai_backward_compat(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
        from langchain_openai import ChatOpenAI
        model = build_chat_model()
        assert isinstance(model, ChatOpenAI)

    def test_missing_anthropic_api_key_raises_error(self, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        with pytest.raises(MissingAPIKeyError) as exc_info:
            build_chat_model(provider="anthropic")
        assert "ANTHROPIC_API_KEY" in str(exc_info.value)

    def test_empty_anthropic_api_key_raises_error(self, monkeypatch):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "")
        with pytest.raises(MissingAPIKeyError):
            build_chat_model(provider="anthropic")

    def test_anthropic_model_name_passed_through(self, monkeypatch):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
        model = build_chat_model(provider="anthropic",
                                 model_name="claude-sonnet-4-20250514")
        assert model.model == "claude-sonnet-4-20250514"


class TestSensitiveMetadataRedaction:
    """Sensitive fields are redacted before reaching LLM context."""

    def test_redact_context_removes_server(self):
        from tableau_migrate.agent.llm import redact_llm_context
        ctx = {"name": "sales", "server": "db.internal.corp",
               "formula": "SUM([Sales])"}
        result = redact_llm_context(ctx)
        assert result["name"] == "sales"
        assert "[REDACTED]" in str(result["server"])

    def test_redact_context_removes_password(self):
        from tableau_migrate.agent.llm import redact_llm_context
        ctx = {"name": "field", "password": "hunter2"}
        result = redact_llm_context(ctx)
        assert "[REDACTED]" in str(result["password"])

    def test_redact_context_preserves_safe_fields(self):
        from tableau_migrate.agent.llm import redact_llm_context
        ctx = {"name": "revenue", "formula": "SUM([Rev])", "datatype": "real"}
        result = redact_llm_context(ctx)
        assert result["name"] == "revenue"
        assert result["formula"] == "SUM([Rev])"
        assert result["datatype"] == "real"

    def test_redact_context_removes_api_key(self):
        from tableau_migrate.agent.llm import redact_llm_context
        ctx = {"api_key": "secret-123", "name": "field"}
        result = redact_llm_context(ctx)
        assert "[REDACTED]" in str(result["api_key"])
