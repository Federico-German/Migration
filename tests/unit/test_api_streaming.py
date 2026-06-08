"""Tests for WebSocket streaming bridge (task 5.1)."""
import json
import pytest


@pytest.mark.unit
@pytest.mark.asyncio
async def test_stream_events_yields_phase_events():
    from tableau_migrate.api.streaming import stream_migration_events

    async def mock_astream():
        yield {"ingest": {"status": "complete"}}
        yield {"analyze": {"status": "running"}}

    events = []
    async for event in stream_migration_events(mock_astream()):
        events.append(event)

    assert len(events) == 2
    payloads = [json.loads(e) for e in events]
    phases = [p["phase"] for p in payloads]
    assert "ingest" in phases
    assert "analyze" in phases


@pytest.mark.unit
@pytest.mark.asyncio
async def test_stream_events_includes_status():
    from tableau_migrate.api.streaming import stream_migration_events

    async def mock_astream():
        yield {"ingest": {"status": "complete"}}

    events = []
    async for event in stream_migration_events(mock_astream()):
        events.append(json.loads(event))

    assert events[0]["status"] == "complete"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_stream_events_handles_empty():
    from tableau_migrate.api.streaming import stream_migration_events

    async def mock_astream():
        return
        yield  # make it an async generator

    events = []
    async for event in stream_migration_events(mock_astream()):
        events.append(event)

    assert events == []
