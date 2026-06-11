"""Tests for run_pipeline() — tasks 1.1-1.10 (RED phase)."""
from __future__ import annotations

import json
import uuid
from unittest.mock import MagicMock, patch

import pytest


_REQUIRED_STATE_KEYS = {
    "input_path",
    "output_dir",
    "mode",
    "config",
    "raw_inventory",
    "normalized_model",
    "semantic_graph_json",
    "semantic_model",
    "reasoning_log",
    "generated_artifacts",
    "migration_plan",
    "validation_results",
    "needs_refinement",
    "refinement_feedback",
    "refinement_count",
    "decision_log",
    "unsupported_features",
    "pending_human_decisions",
    "human_responses",
    "messages",
}


def _make_stub_graph(chunks=None):
    """Return a mock graph whose .stream() yields the given chunks."""
    if chunks is None:
        chunks = [{"ingest": {"raw_inventory": {}}}, {
            "generate": {"generated_artifacts": {}}}]
    mock_graph = MagicMock()
    mock_graph.stream.return_value = iter(chunks)
    return mock_graph


def _make_stub_write_run_artifacts():
    return MagicMock()


# ---------------------------------------------------------------------------
# 1.1  .running written before graph execution
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_running_marker_written_before_graph(tmp_path):
    """1.1 .running exists before graph starts."""
    running_written_before = []

    def _fake_stream(initial_state):
        running_written_before.append((tmp_path / ".running").exists())
        return iter([])

    stub_graph = MagicMock()
    stub_graph.stream.side_effect = _fake_stream

    with patch("tableau_migrate.pipeline.build_graph", return_value=stub_graph), \
            patch("tableau_migrate.pipeline.write_run_artifacts"):
        from tableau_migrate.pipeline import run_pipeline
        run_pipeline(input_path=tmp_path, output_dir=tmp_path)

    assert running_written_before == [
        True], ".running was not present before graph.stream() was called"


# ---------------------------------------------------------------------------
# 1.2  success path: .complete written, .running removed, final_state returned
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_complete_marker_on_success(tmp_path):
    """1.2 .complete exists and .running removed after successful run."""
    stub_graph = _make_stub_graph()

    with patch("tableau_migrate.pipeline.build_graph", return_value=stub_graph), \
            patch("tableau_migrate.pipeline.write_run_artifacts"):
        from tableau_migrate.pipeline import run_pipeline
        result = run_pipeline(input_path=tmp_path, output_dir=tmp_path)

    assert (tmp_path / ".complete").exists()
    assert not (tmp_path / ".running").exists()
    assert isinstance(result, dict)


# ---------------------------------------------------------------------------
# 1.3  failure path: .failed written, .running removed, exception re-raised
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_failed_marker_on_exception(tmp_path):
    """1.3 .failed written and .running removed when graph raises."""
    stub_graph = MagicMock()
    stub_graph.stream.side_effect = RuntimeError("boom")

    with patch("tableau_migrate.pipeline.build_graph", return_value=stub_graph), \
            patch("tableau_migrate.pipeline.write_run_artifacts"), \
            pytest.raises(RuntimeError, match="boom"):
        from tableau_migrate.pipeline import run_pipeline
        run_pipeline(input_path=tmp_path, output_dir=tmp_path)

    assert (tmp_path / ".failed").exists()
    assert not (tmp_path / ".running").exists()


# ---------------------------------------------------------------------------
# 1.4  auto-generated UUID run_id
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_auto_generated_run_id(tmp_path):
    """1.4 A UUID4 run_id is generated when none supplied."""
    captured_ids = []

    def _fake_stream(initial_state):
        captured_ids.append(initial_state.get("config", {}).get("run_id"))
        return iter([])

    stub_graph = MagicMock()
    stub_graph.stream.side_effect = _fake_stream

    with patch("tableau_migrate.pipeline.build_graph", return_value=stub_graph), \
            patch("tableau_migrate.pipeline.write_run_artifacts"):
        from tableau_migrate.pipeline import run_pipeline
        run_pipeline(input_path=tmp_path, output_dir=tmp_path)

    assert len(captured_ids) == 1
    generated_id = captured_ids[0]
    assert generated_id is not None
    # Must be a valid UUID4
    parsed = uuid.UUID(generated_id, version=4)
    assert str(parsed) == generated_id


# ---------------------------------------------------------------------------
# 1.5  caller-supplied run_id is used
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_caller_supplied_run_id(tmp_path):
    """1.5 Caller-supplied run_id is threaded through config."""
    captured_ids = []

    def _fake_stream(initial_state):
        captured_ids.append(initial_state.get("config", {}).get("run_id"))
        return iter([])

    stub_graph = MagicMock()
    stub_graph.stream.side_effect = _fake_stream

    with patch("tableau_migrate.pipeline.build_graph", return_value=stub_graph), \
            patch("tableau_migrate.pipeline.write_run_artifacts"):
        from tableau_migrate.pipeline import run_pipeline
        run_pipeline(input_path=tmp_path,
                     output_dir=tmp_path, run_id="abc-123")

    assert captured_ids == ["abc-123"]


# ---------------------------------------------------------------------------
# 1.6  initial_state contains all required keys
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_initial_state_has_all_required_keys(tmp_path):
    """1.6 initial_state passed to graph.stream contains all required graph keys."""
    captured_states = []

    def _fake_stream(initial_state):
        captured_states.append(initial_state)
        return iter([])

    stub_graph = MagicMock()
    stub_graph.stream.side_effect = _fake_stream

    with patch("tableau_migrate.pipeline.build_graph", return_value=stub_graph), \
            patch("tableau_migrate.pipeline.write_run_artifacts"):
        from tableau_migrate.pipeline import run_pipeline
        run_pipeline(input_path=tmp_path, output_dir=tmp_path)

    assert len(captured_states) == 1
    missing = _REQUIRED_STATE_KEYS - set(captured_states[0].keys())
    assert not missing, f"Missing keys in initial_state: {missing}"


# ---------------------------------------------------------------------------
# 1.7  stop_after injects into config
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_stop_after_injects_into_config(tmp_path):
    """1.7 run_pipeline(stop_after='analyze') sets state['config']['stop_after']."""
    captured_states = []

    def _fake_stream(initial_state):
        captured_states.append(initial_state)
        return iter([])

    stub_graph = MagicMock()
    stub_graph.stream.side_effect = _fake_stream

    with patch("tableau_migrate.pipeline.build_graph", return_value=stub_graph), \
            patch("tableau_migrate.pipeline.write_run_artifacts"):
        from tableau_migrate.pipeline import run_pipeline
        run_pipeline(input_path=tmp_path, output_dir=tmp_path,
                     stop_after="analyze")

    assert captured_states[0]["config"]["stop_after"] == "analyze"


# ---------------------------------------------------------------------------
# 1.8  events.jsonl contains run_start and run_end events
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_events_jsonl_contains_run_start_and_run_end(tmp_path):
    """1.8 events.jsonl written at output_dir root has run_start and run_end."""
    stub_graph = _make_stub_graph([])

    with patch("tableau_migrate.pipeline.build_graph", return_value=stub_graph), \
            patch("tableau_migrate.pipeline.write_run_artifacts"):
        from tableau_migrate.pipeline import run_pipeline
        run_pipeline(input_path=tmp_path, output_dir=tmp_path)

    events_path = tmp_path / "events.jsonl"
    assert events_path.exists(), "events.jsonl not written"
    lines = [
        json.loads(ln)
        for ln in events_path.read_text().splitlines()
        if ln.strip()
    ]
    event_types = [e.get("type") for e in lines]
    assert "run_start" in event_types, f"run_start missing from {event_types}"
    assert "run_end" in event_types, f"run_end missing from {event_types}"


# ---------------------------------------------------------------------------
# 1.9  each streamed node chunk emits a "node" event in events.jsonl
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_node_chunks_emitted_as_events(tmp_path):
    """1.9 Each node chunk from graph.stream is written to events.jsonl as type='node'."""
    chunks = [
        {"ingest": {"raw_inventory": {"x": 1}}},
        {"generate": {"generated_artifacts": {}}},
    ]
    stub_graph = _make_stub_graph(chunks)

    with patch("tableau_migrate.pipeline.build_graph", return_value=stub_graph), \
            patch("tableau_migrate.pipeline.write_run_artifacts"):
        from tableau_migrate.pipeline import run_pipeline
        run_pipeline(input_path=tmp_path, output_dir=tmp_path)

    lines = [
        json.loads(ln)
        for ln in (tmp_path / "events.jsonl").read_text().splitlines()
        if ln.strip()
    ]
    node_events = [e for e in lines if e.get("type") == "node"]
    assert len(
        node_events) == 2, f"Expected 2 node events, got {len(node_events)}"
    node_names = {e.get("node") for e in node_events}
    assert node_names == {"ingest", "generate"}


# ---------------------------------------------------------------------------
# 1.10  final_state is accumulated merge of all streamed node outputs
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_final_state_accumulates_all_node_outputs(tmp_path):
    """1.10 final_state merges outputs from all streamed nodes."""
    chunks = [
        {"ingest": {"raw_inventory": {"ds": "orders"}}},
        {"generate": {"generated_artifacts": {"a.lkml": "view: a {}"}}},
    ]
    stub_graph = _make_stub_graph(chunks)

    with patch("tableau_migrate.pipeline.build_graph", return_value=stub_graph), \
            patch("tableau_migrate.pipeline.write_run_artifacts"):
        from tableau_migrate.pipeline import run_pipeline
        result = run_pipeline(input_path=tmp_path, output_dir=tmp_path)

    assert result.get("raw_inventory") == {"ds": "orders"}
    assert result.get("generated_artifacts") == {"a.lkml": "view: a {}"}


# ---------------------------------------------------------------------------
# 1.11  append-only keys accumulate across nodes (not overwritten)
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_reasoning_log_accumulates_across_phases(tmp_path):
    """1.11 reasoning_log from analyze and generate must both survive.

    Reproduces the bug where pipeline.py used dict.update() which
    overwrites list keys instead of appending (ignoring LangGraph
    reducer semantics).
    """
    analyze_record = {
        "phase": "analyze",
        "decision": "semantic analysis for DS",
    }
    generate_record = {
        "phase": "generate",
        "decision": "LookML gen for view X",
    }
    chunks = [
        {"analyze": {"reasoning_log": [analyze_record]}},
        {"generate": {"reasoning_log": [generate_record]}},
    ]
    stub_graph = _make_stub_graph(chunks)

    with patch(
        "tableau_migrate.pipeline.build_graph",
        return_value=stub_graph,
    ), patch("tableau_migrate.pipeline.write_run_artifacts"):
        from tableau_migrate.pipeline import run_pipeline
        result = run_pipeline(
            input_path=tmp_path, output_dir=tmp_path,
        )

    log = result.get("reasoning_log", [])
    phases = [r["phase"] for r in log]
    assert "analyze" in phases, (
        f"analyze record missing from reasoning_log: {phases}"
    )
    assert "generate" in phases, (
        f"generate record missing from reasoning_log: {phases}"
    )
    assert len(log) == 2, (
        f"Expected 2 reasoning_log entries, got {len(log)}: {log}"
    )
