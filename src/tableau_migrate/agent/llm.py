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

_DEFAULT_MODEL = "gpt-4o-mini"


class MissingAPIKeyError(ValueError):
    """Raised when OPENAI_API_KEY is not set or is empty."""


def build_chat_model(
    model_name: str = _DEFAULT_MODEL,
    temperature: float = 0,
    **kwargs: Any,
):
    """Build a LangChain ChatOpenAI instance for the migration agent.

    Reads the API key from the ``OPENAI_API_KEY`` environment variable.

    Args:
        model_name: The OpenAI model name to use.
        temperature: Sampling temperature. Defaults to 0 for determinism.
        **kwargs: Additional kwargs forwarded to ChatOpenAI.

    Returns:
        A configured ``ChatOpenAI`` instance.

    Raises:
        MissingAPIKeyError: If OPENAI_API_KEY is not set or empty.
    """
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise MissingAPIKeyError(
            "OPENAI_API_KEY environment variable is not set or empty. "
            "Set it before running the migration agent."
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
