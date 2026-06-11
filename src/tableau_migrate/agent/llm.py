"""LangChain ChatOpenAI setup for the LangGraph migration agent.

This module provides the LangChain-based LLM used by graph phase nodes.
It reads the API key from the environment, defaults to temperature=0, and
supports tool-calling via bind_tools().
"""
from __future__ import annotations

import os
from typing import Any

_SENSITIVE_KEYS = frozenset({
    "server", "host", "hostname", "password", "api_key",
    "token", "connection_string", "user", "username",
    "dbname", "secret",
})

_DEFAULT_MODEL = "gpt-4.1"
_DEFAULT_PROVIDER = "openai"

_PROVIDER_API_KEY_ENV: dict[str, str] = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
}


class MissingAPIKeyError(ValueError):
    """Raised when the provider API key env var is not set or is empty."""


def build_chat_model(
    model_name: str = _DEFAULT_MODEL,
    temperature: float = 0,
    provider: str = _DEFAULT_PROVIDER,
    **kwargs: Any,
):
    """Build a LangChain chat model instance for the migration agent.

    Dispatches to ``ChatOpenAI`` or ``ChatAnthropic`` based on ``provider``.
    Reads the API key from the appropriate environment variable.

    Args:
        model_name: The model name to use.
        temperature: Sampling temperature. Defaults to 0 for determinism.
        provider: LLM provider — ``"openai"`` (default) or ``"anthropic"``.
        **kwargs: Additional kwargs forwarded to the chat model constructor.

    Returns:
        A configured ``ChatOpenAI`` or ``ChatAnthropic`` instance.

    Raises:
        MissingAPIKeyError: If the provider API key env var is not set or empty.
    """
    env_var = _PROVIDER_API_KEY_ENV.get(provider, "OPENAI_API_KEY")
    api_key = os.environ.get(env_var, "").strip()
    if not api_key:
        raise MissingAPIKeyError(
            f"{env_var} environment variable is not set or empty. "
            "Set it before running the migration agent."
        )

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=model_name,
            temperature=temperature,
            api_key=api_key,
            **kwargs,
        )

    from langchain_openai import ChatOpenAI
    return ChatOpenAI(
        model=model_name,
        temperature=temperature,
        api_key=api_key,
        **kwargs,
    )


def redact_llm_context(context: dict[str, Any]) -> dict[str, Any]:
    """Redact sensitive fields from a context dict before sending to the LLM.

    Args:
        context: A dict of field metadata or workbook context.

    Returns:
        A copy of the dict with sensitive values replaced by "[REDACTED]".
    """
    return {
        k: ("[REDACTED]" if k.lower() in _SENSITIVE_KEYS else v)
        for k, v in context.items()
    }
