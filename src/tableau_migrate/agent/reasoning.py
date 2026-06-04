"""Reasoning records for the LangGraph migration agent.

Every LLM decision is logged as a ReasoningRecord — an append-only entry
that captures the decision, how the agent reasoned, what alternatives were
considered, how confident it was, and how many tokens were used.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from typing_extensions import TypedDict


class TokenUsage(TypedDict):
    input_tokens: int
    output_tokens: int
    total_tokens: int


class ReasoningRecord(TypedDict):
    id: str
    phase: str
    decision: str
    reasoning_chain: list[str]
    alternatives_considered: list[str]
    confidence: float
    token_usage: TokenUsage
    timestamp: str


_REDACT_KEYS = frozenset({
    "password", "api_key", "secret", "token",
    "connection_string", "server", "host",
})


def create_reasoning_record(
    phase: str,
    decision: str,
    reasoning_chain: list[str],
    alternatives_considered: list[str],
    confidence: float,
    token_usage: Optional[dict[str, int]] = None,
) -> ReasoningRecord:
    """Create a new reasoning record.

    Args:
        phase: The agent phase that produced this record
               ("ingest", "analyze", "generate", "validate").
        decision: A human-readable description of the decision made.
        reasoning_chain: Ordered list of reasoning steps that led to the
                         decision.
        alternatives_considered: List of alternatives that were considered
                                  and rejected, with brief justifications.
        confidence: Float between 0.0 and 1.0 indicating decision confidence.
        token_usage: Optional dict with input_tokens, output_tokens,
                     total_tokens. Defaults to all zeros.

    Returns:
        A ReasoningRecord TypedDict.
    """
    if token_usage is None:
        token_usage = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}

    return ReasoningRecord(
        id=str(uuid.uuid4()),
        phase=phase,
        decision=decision,
        reasoning_chain=list(reasoning_chain),
        alternatives_considered=list(alternatives_considered),
        confidence=float(confidence),
        token_usage=TokenUsage(
            input_tokens=token_usage.get("input_tokens", 0),
            output_tokens=token_usage.get("output_tokens", 0),
            total_tokens=token_usage.get("total_tokens", 0),
        ),
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


def serialize_reasoning_log(log: list[ReasoningRecord]) -> str:
    """Serialize a reasoning log to a JSON string.

    Sensitive fields are redacted before serialization.

    Args:
        log: List of ReasoningRecord dicts.

    Returns:
        JSON string representation of the log.
    """
    safe_log = [_redact_record(record) for record in log]
    return json.dumps(safe_log, indent=2, default=str)


def _redact_record(record: dict[str, Any]) -> dict[str, Any]:
    """Recursively redact sensitive keys from a record dict."""
    if isinstance(record, dict):
        return {
            k: ("[REDACTED]" if k.lower() in _REDACT_KEYS
                else _redact_record(v))
            for k, v in record.items()
        }
    if isinstance(record, list):
        return [_redact_record(item) for item in record]
    return record
