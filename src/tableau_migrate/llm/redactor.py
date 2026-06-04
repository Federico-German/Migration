"""Sensitive-field redaction and prompt allowlist filtering."""
from __future__ import annotations

from typing import Any, Dict, Set

# Fields whose values are always redacted before being sent to any LLM
_SENSITIVE_FIELDS = {
    "password",
    "api_key",
    "token",
    "secret",
    "connection_string",
    "server",
    "host",
    "hostname",
    "user",
    "username",
    "email",
    "dbname",
}

_REDACTED = "[REDACTED]"


def redact_sensitive(context: Dict[str, Any]) -> Dict[str, Any]:
    """Replace sensitive field values with ``[REDACTED]``.

    Args:
        context: Arbitrary dict that may contain sensitive data.

    Returns:
        A new dict with sensitive keys replaced by ``[REDACTED]``.
    """
    return {
        k: (_REDACTED if k.lower() in _SENSITIVE_FIELDS else v)
        for k, v in context.items()
    }


def apply_field_allowlist(
    context: Dict[str, Any],
    allowed: Set[str],
) -> Dict[str, Any]:
    """Keep only the fields in ``allowed``, dropping everything else.

    Args:
        context: Arbitrary dict from which to filter.
        allowed: Set of field names to retain.

    Returns:
        A new dict containing only the allowed keys.
    """
    return {k: v for k, v in context.items() if k in allowed}
