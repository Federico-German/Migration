"""LLM provider: protocol + OpenAIProvider implementation."""
from __future__ import annotations

import json
import time
from typing import Any, Callable, Dict, List, Optional, Protocol

from tableau_migrate.llm.redactor import redact_sensitive
from tableau_migrate.llm.audit import LLMAuditRecord

_CLASSIFY_FIELD_ALLOWLIST = {
    "name", "formula", "datatype", "role", "label",
}

_SENSITIVE_FIELDS = {
    "server", "host", "hostname", "password", "api_key",
    "token", "connection_string", "user", "username", "dbname",
}


class LLMProvider(Protocol):
    """Protocol that all LLM providers must satisfy."""

    def classify_field(self, field_info: Dict[str, Any]) -> Dict[str, Any]:
        ...


class OpenAIProvider:
    """OpenAI-backed LLM provider.

    Args:
        api_key: The OpenAI API key (never included in prompts or audit records).
        model: Model name to use.
        max_retries: Number of attempts on transient errors.
        _client: Optional pre-built client (for testing).
        _audit_log: Optional list to append LLMAuditRecord instances into.
        _sleep_fn: Optional sleep function (injectable for testing).
    """

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o-mini",
        max_retries: int = 3,
        _client: Any = None,
        _audit_log: Optional[List[LLMAuditRecord]] = None,
        _sleep_fn: Optional[Callable[[float], None]] = None,
    ) -> None:
        self._api_key = api_key
        self.model = model
        self.max_retries = max_retries
        self._audit_log = _audit_log
        self._sleep = _sleep_fn if _sleep_fn is not None else time.sleep

        if _client is not None:
            self._client = _client
        else:
            self._client = self._build_client()

    def _build_client(self) -> Any:
        """Lazily import and build the OpenAI SDK client."""
        import openai
        return openai.OpenAI(api_key=self._api_key)

    def classify_field(self, field_info: Dict[str, Any]) -> Dict[str, Any]:
        """Classify a field using the OpenAI chat completions API.

        Args:
            field_info: Dict with field metadata (sensitive fields redacted).

        Returns:
            Dict with 'category', 'confidence', 'reason', and optional 'warning'.
        """
        safe_info = redact_sensitive(field_info)
        prompt = self._build_classify_prompt(safe_info)
        input_summary = f"classify_field: {safe_info.get('name', 'unknown')}"

        raw_content = self._call_with_retry(prompt)
        if raw_content is None:
            warning = (
                "OpenAI call failed; retry limit reached. "
                "Marking as needs_human_review."
            )
            self._record_audit(
                input_summary=input_summary,
                output_summary="[retry exhausted]",
                decision="needs_human_review",
                confidence=0.0,
                reason="LLM call failed after exhausting retries.",
                human_review_recommended=True,
                warning=warning,
            )
            return {
                "category": "needs_human_review",
                "confidence": 0.0,
                "reason": "LLM call failed after exhausting retries.",
                "warning": warning,
            }

        parsed = self._parse_response(raw_content)
        self._record_audit(
            input_summary=input_summary,
            output_summary=raw_content[:200],
            decision=parsed.get("category", "needs_human_review"),
            confidence=float(parsed.get("confidence", 0.0)),
            reason=parsed.get("reason", ""),
            human_review_recommended=(
                parsed.get("category") == "needs_human_review"
            ),
            warning=parsed.get("warning"),
        )
        return parsed

    def _build_classify_prompt(self, safe_info: Dict[str, Any]) -> str:
        return (
            "You are a Tableau-to-LookML migration assistant. "
            "Classify the following field into exactly one of: "
            "dimension, measure, date_dimension_group, calculated_dimension, "
            "calculated_measure, parameter, filter, unsupported, needs_human_review.\n"
            f"Field info: {json.dumps(safe_info)}\n"
            "Respond with JSON: {\"category\": \"...\", \"confidence\": 0.0-1.0, "
            "\"reason\": \"...\"}"
        )

    def _call_with_retry(self, prompt: str) -> Optional[str]:
        """Call OpenAI with retry/backoff. Returns raw content or None."""
        delay = 1.0
        for attempt in range(self.max_retries):
            try:
                response = self._client.chat.completions.create(
                    model=self.model,
                    temperature=0,
                    messages=[{"role": "user", "content": prompt}],
                )
                return response.choices[0].message.content
            except Exception:
                if attempt < self.max_retries - 1:
                    self._sleep(delay)
                    delay *= 2
        return None

    def _parse_response(self, content: str) -> Dict[str, Any]:
        """Parse LLM JSON response, falling back to needs_human_review."""
        try:
            data = json.loads(content)
            if "category" not in data:
                raise ValueError("Missing 'category' key")
            return {
                "category": str(data.get("category", "needs_human_review")),
                "confidence": float(data.get("confidence", 0.5)),
                "reason": str(data.get("reason", "LLM-assisted classification.")),
            }
        except (json.JSONDecodeError, ValueError, TypeError):
            warning = (
                f"LLM returned unparseable output: {content[:80]!r}; "
                "marking as needs_human_review."
            )
            return {
                "category": "needs_human_review",
                "confidence": 0.0,
                "reason": "LLM output could not be parsed.",
                "warning": warning,
            }

    def _record_audit(
        self,
        input_summary: str,
        output_summary: str,
        decision: str,
        confidence: float,
        reason: str,
        human_review_recommended: bool = False,
        warning: Optional[str] = None,
    ) -> None:
        if self._audit_log is None:
            return
        record = LLMAuditRecord(
            provider="openai",
            model=self.model,
            input_summary=input_summary,
            output_summary=output_summary,
            decision=decision,
            confidence=min(max(confidence, 0.0), 1.0),
            reason=reason,
            human_review_recommended=human_review_recommended,
            warning=warning,
        )
        self._audit_log.append(record)


def get_llm_provider(
    provider_name: str,
    api_key: str,
    **kwargs: Any,
) -> LLMProvider:
    """Factory: return the configured LLM provider.

    Args:
        provider_name: Currently only 'openai' is supported.
        api_key: API key for the provider.
        **kwargs: Forwarded to the provider constructor.

    Returns:
        A configured LLMProvider instance.

    Raises:
        ValueError: If provider_name is not a known provider.
    """
    if provider_name == "openai":
        return OpenAIProvider(api_key=api_key, **kwargs)
    if provider_name == "anthropic":
        raise NotImplementedError(
            "AnthropicProvider is not yet implemented in the SDK path. "
            "Use build_chat_model(provider='anthropic') from agent.llm for LangChain-based usage."
        )
    raise ValueError(
        f"Unknown LLM provider {provider_name!r}. Supported: 'openai', 'anthropic'."
    )
