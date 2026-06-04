"""Integration tests for the LangGraph migration agent (Task 17 / 18.6.3)."""
import os
from pathlib import Path
from unittest.mock import MagicMock

from langchain_core.messages import AIMessage, ToolCall

from tableau_migrate.agent.schemas import (
    EnrichedSemanticModel,
    FieldSchema,
    ViewSchema,
)

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures"
SIMPLE_TWB = FIXTURES_DIR / "simple_workbook.twb"


def _ai_msg(content="done"):
    msg = AIMessage(content=content)
    msg.tool_calls = []
    msg.usage_metadata = {
        "input_tokens": 10, "output_tokens": 5, "total_tokens": 15
    }
    return msg


def _make_mock_llm(output_dir: str):
    """Build a mock LLM for integration tests."""
    field = FieldSchema(
        name="order_id", original_name="[Order ID]",
        lookml_type="dimension", datatype="string",
        sql="${TABLE}.order_id", label="Order ID",
        description=None, migration_risk="low",
        confidence=0.95, reasoning="plain column",
        needs_human_review=False, formula=None,
        primary_key=True, hidden=False,
        value_format_name=None, timeframes=None, measure_type=None,
    )
    view = ViewSchema(
        name="superstore",
        source_datasource="Sample - Superstore",
        fields=[field],
    )
    enriched = EnrichedSemanticModel(
        views=[view], relationships=[], warnings=[]
    )
    structured_llm = MagicMock()
    structured_llm.invoke.return_value = enriched

    write_path = os.path.join(output_dir, "superstore.view.lkml")
    content = "view: superstore {\n  dimension: order_id { type: string }\n}"
    write_call = ToolCall(
        name="write_lookml_file",
        args={"path": write_path, "content": content},
        id="tc1",
    )
    write_msg = AIMessage(content="writing file")
    write_msg.tool_calls = [write_call]
    write_msg.usage_metadata = {
        "input_tokens": 20, "output_tokens": 10, "total_tokens": 30
    }

    main_llm = MagicMock()
    main_llm.invoke.side_effect = [
        _ai_msg(),
        write_msg,
        _ai_msg(),
    ]
    main_llm.with_structured_output.return_value = structured_llm
    main_llm.bind_tools.return_value = main_llm
    return main_llm


def _make_initial_state(
    twb_path: str, output_dir: str, mode: str = "auto", llm=None
):
    if llm is None:
        llm = _make_mock_llm(output_dir)
    return {
        "input_path": twb_path,
        "output_dir": output_dir,
        "mode": mode,
        "config": {"llm": llm},
        "raw_inventory": {},
        "semantic_model": {},
        "reasoning_log": [],
        "migration_plan": {},
        "generated_artifacts": {},
        "validation_results": [],
        "needs_refinement": False,
        "refinement_feedback": "",
        "refinement_count": 0,
        "pending_human_decisions": [],
        "human_responses": [],
        "messages": [],
    }


class TestOfflineModeEndToEnd:
    """Offline mode: .twb → ingest → analyze → generate → validate."""

    def test_ingest_phase_runs_on_real_twb(self, tmp_path):
        from tableau_migrate.agent.phases import run_ingest_phase
        state = _make_initial_state(str(SIMPLE_TWB), str(tmp_path))
        result = run_ingest_phase(state)
        assert "raw_inventory" in result
        assert "error" not in result["raw_inventory"]
        assert "datasources" in result["raw_inventory"]

    def test_graph_runs_ingest_without_error(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        graph = build_auto_graph()
        state = _make_initial_state(str(SIMPLE_TWB), str(tmp_path))
        result = graph.invoke(state)
        assert "raw_inventory" in result
        assert "error" not in result.get("raw_inventory", {})

    def test_full_pipeline_completes_without_exception(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        graph = build_auto_graph()
        state = _make_initial_state(str(SIMPLE_TWB), str(tmp_path))
        result = graph.invoke(state)
        assert isinstance(result, dict)
        assert "raw_inventory" in result
        assert "semantic_model" in result
        assert "generated_artifacts" in result
        assert "validation_results" in result

    def test_reasoning_log_is_list_after_full_run(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        graph = build_auto_graph()
        state = _make_initial_state(str(SIMPLE_TWB), str(tmp_path))
        result = graph.invoke(state)
        assert isinstance(result.get("reasoning_log"), list)


class TestAutoModeNeverInterrupts:
    """Auto mode completes without any interruptions."""

    def test_auto_mode_runs_to_completion(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        graph = build_auto_graph()
        state = _make_initial_state(str(SIMPLE_TWB), str(tmp_path))
        result = graph.invoke(state)
        assert isinstance(result, dict)

    def test_auto_mode_has_no_pending_decisions_at_end(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        graph = build_auto_graph()
        state = _make_initial_state(str(SIMPLE_TWB), str(tmp_path))
        result = graph.invoke(state)
        assert result.get("pending_human_decisions", []) == []


class TestAssistedModeCheckpointing:
    """Assisted mode with checkpointer can be built and invoked."""

    def test_assisted_graph_builds_with_checkpointer(self):
        from tableau_migrate.agent.hitl import build_assisted_graph
        graph = build_assisted_graph()
        assert graph is not None

    def test_assisted_graph_invokable_with_thread_config(self, tmp_path):
        from tableau_migrate.agent.hitl import build_assisted_graph
        graph = build_assisted_graph(interrupt_before=["analyze"])
        state = _make_initial_state(str(SIMPLE_TWB), str(tmp_path))
        state["config"] = {}
        config = {"configurable": {"thread_id": "test-thread-1"}}
        result = graph.invoke(state, config=config)
        assert isinstance(result, dict)


class TestReasoningLogNoSecrets:
    """Reasoning log never contains secrets across all phases."""

    def test_no_secrets_in_reasoning_log(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        from tableau_migrate.agent.reasoning import serialize_reasoning_log
        graph = build_auto_graph()
        state = _make_initial_state(str(SIMPLE_TWB), str(tmp_path))
        result = graph.invoke(state)
        log = result.get("reasoning_log", [])
        serialized = serialize_reasoning_log(log)
        assert "password" not in serialized.lower() or (
            "password" in serialized.lower() and
            "[REDACTED]" in serialized
        )
        assert "sk-" not in serialized


class TestMCPToolsAbsentWithoutCredentials:
    """Without MCP credentials, only custom tools are available."""

    def test_offline_mode_has_no_mcp_tools(self):
        from tableau_migrate.agent.mcp import build_tool_set, detect_mode
        mode = detect_mode(input_path="/fake/file.twb", mcp_credentials=None)
        tools = build_tool_set(mode=mode, mcp_tools=[])
        names = [t.name for t in tools]
        assert "read_twb_file" in names
        assert not any("mcp" in n.lower() for n in names)

    def test_mcp_tools_present_when_provided(self):
        from unittest.mock import MagicMock
        from tableau_migrate.agent.mcp import build_tool_set
        fake_tool = MagicMock()
        fake_tool.name = "tableau_get_metadata"
        tools = build_tool_set(mode="live", mcp_tools=[fake_tool])
        names = [t.name for t in tools]
        assert "tableau_get_metadata" in names


def _make_state_with_logger(tmp_path):
    """Build initial state with a real RunLogger attached."""
    import uuid
    from tableau_migrate.agent.logging import RunLogger
    run_id = str(uuid.uuid4())
    logger = RunLogger(run_id=run_id, output_dir=tmp_path)
    llm = _make_mock_llm(str(tmp_path))
    state = _make_initial_state(str(SIMPLE_TWB), str(tmp_path), llm=llm)
    state["config"]["run_logger"] = logger
    return state, logger


class TestRunLoggingEndToEnd:
    """Task 6.1 — log file shape after a full graph run."""

    def test_logs_dir_created_after_run(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        state, _ = _make_state_with_logger(tmp_path)
        graph = build_auto_graph()
        graph.invoke(state)
        assert (tmp_path / "logs").is_dir()

    def test_exactly_one_jsonl_file_created(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        state, _ = _make_state_with_logger(tmp_path)
        graph = build_auto_graph()
        graph.invoke(state)
        jsonl_files = list((tmp_path / "logs").glob("*.jsonl"))
        assert len(jsonl_files) == 1

    def test_all_lines_are_valid_json(self, tmp_path):
        import json
        from tableau_migrate.agent.hitl import build_auto_graph
        state, logger = _make_state_with_logger(tmp_path)
        graph = build_auto_graph()
        graph.invoke(state)
        lines = logger.log_path.read_text().splitlines()
        assert len(lines) > 0
        for line in lines:
            parsed = json.loads(line)
            assert isinstance(parsed, dict)

    def test_log_contains_phase_start_events(self, tmp_path):
        import json
        from tableau_migrate.agent.hitl import build_auto_graph
        state, logger = _make_state_with_logger(tmp_path)
        graph = build_auto_graph()
        graph.invoke(state)
        events = [
            json.loads(line_)["event"]
            for line_ in logger.log_path.read_text().splitlines()
        ]
        assert "phase_start" in events

    def test_log_contains_phase_end_events(self, tmp_path):
        import json
        from tableau_migrate.agent.hitl import build_auto_graph
        state, logger = _make_state_with_logger(tmp_path)
        graph = build_auto_graph()
        graph.invoke(state)
        events = [
            json.loads(line_)["event"]
            for line_ in logger.log_path.read_text().splitlines()
        ]
        assert "phase_end" in events


class TestRunLoggingTokenAccumulation:
    """Task 6.2 — react_iter token_usage fields are present."""

    def test_react_iter_events_have_token_usage(self, tmp_path):
        import json
        from tableau_migrate.agent.hitl import build_auto_graph
        state, logger = _make_state_with_logger(tmp_path)
        graph = build_auto_graph()
        graph.invoke(state)
        lines = logger.log_path.read_text().splitlines()
        react_iters = [
            json.loads(ln) for ln in lines
            if json.loads(ln).get("event") == "react_iter"
        ]
        for evt in react_iters:
            assert "token_usage" in evt
            assert "total_tokens" in evt["token_usage"]

    def test_react_iter_events_have_phase_and_context(self, tmp_path):
        import json
        from tableau_migrate.agent.hitl import build_auto_graph
        state, logger = _make_state_with_logger(tmp_path)
        graph = build_auto_graph()
        graph.invoke(state)
        lines = logger.log_path.read_text().splitlines()
        react_iters = [
            json.loads(ln) for ln in lines
            if json.loads(ln).get("event") == "react_iter"
        ]
        for evt in react_iters:
            assert "phase" in evt
            assert "iteration" in evt


class TestModelFileGeneration:
    """Tasks 4.1 + 4.2 — full graph produces model file with correct content."""

    def test_generated_artifacts_contains_model_file(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        graph = build_auto_graph()
        state = _make_initial_state(str(SIMPLE_TWB), str(tmp_path))
        result = graph.invoke(state)
        artifacts = result.get("generated_artifacts", {})
        model_keys = [k for k in artifacts if "model" in k]
        assert len(model_keys) >= 1

    def test_model_file_path_convention(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        graph = build_auto_graph()
        state = _make_initial_state(str(SIMPLE_TWB), str(tmp_path))
        result = graph.invoke(state)
        artifacts = result.get("generated_artifacts", {})
        expected = str(tmp_path / "migrated.model.lkml")
        assert expected in artifacts

    def test_model_file_contains_connection(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        graph = build_auto_graph()
        state = _make_initial_state(str(SIMPLE_TWB), str(tmp_path))
        result = graph.invoke(state)
        artifacts = result.get("generated_artifacts", {})
        expected = str(tmp_path / "migrated.model.lkml")
        content = artifacts.get(expected, "")
        assert "connection:" in content

    def test_model_file_contains_include_for_each_view(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        graph = build_auto_graph()
        state = _make_initial_state(str(SIMPLE_TWB), str(tmp_path))
        result = graph.invoke(state)
        artifacts = result.get("generated_artifacts", {})
        expected = str(tmp_path / "migrated.model.lkml")
        content = artifacts.get(expected, "")
        semantic_views = result.get("semantic_model", {}).get("views", [])
        for view in semantic_views:
            view_name = view.get("name", "")
            assert f'include: "/views/{view_name}.view.lkml"' in content

    def test_model_file_contains_explore_for_each_view(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        graph = build_auto_graph()
        state = _make_initial_state(str(SIMPLE_TWB), str(tmp_path))
        result = graph.invoke(state)
        artifacts = result.get("generated_artifacts", {})
        expected = str(tmp_path / "migrated.model.lkml")
        content = artifacts.get(expected, "")
        semantic_views = result.get("semantic_model", {}).get("views", [])
        for view in semantic_views:
            view_name = view.get("name", "")
            assert f"explore: {view_name} {{" in content

    def test_artifacts_contain_both_views_and_model(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        graph = build_auto_graph()
        state = _make_initial_state(str(SIMPLE_TWB), str(tmp_path))
        result = graph.invoke(state)
        artifacts = result.get("generated_artifacts", {})
        has_view = any(k.endswith(".view.lkml") for k in artifacts)
        has_model = any("model" in k for k in artifacts)
        assert has_view
        assert has_model


class TestOldRunnerIsGone:
    """Task 6.3 — workflow.runner and workflow.nodes raise ImportError."""

    def test_workflow_runner_raises_import_error(self):
        import pytest
        with pytest.raises(ImportError):
            from tableau_migrate.workflow.runner import run_workflow  # noqa

    def test_workflow_nodes_raises_import_error(self):
        import pytest
        with pytest.raises(ImportError):
            from tableau_migrate.workflow.nodes import node_load_input  # noqa
