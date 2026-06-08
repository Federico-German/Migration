"""Async streaming bridge: LangGraph astream → formatted JSON events."""
from __future__ import annotations

import json
from typing import Any, AsyncGenerator, AsyncIterable


async def stream_migration_events(
    astream: AsyncIterable[dict[str, Any]],
) -> AsyncGenerator[str, None]:
    """Wrap a LangGraph astream() iterator into formatted JSON event strings.

    Each yielded item is a JSON string with at minimum ``phase`` and
    ``status`` keys, ready to be sent over a WebSocket.

    Args:
        astream: An async iterable of LangGraph state-delta dicts where each
            dict has a single key (the node/phase name) mapped to the node's
            output state dict.

    Yields:
        JSON-encoded event strings.
    """
    async for chunk in astream:
        for phase, state in chunk.items():
            if not isinstance(state, dict):
                continue
            event: dict[str, Any] = {
                "phase": phase,
                "status": state.get("status", "complete"),
            }
            for key, value in state.items():
                if key != "status":
                    event[key] = value
            yield json.dumps(event)
