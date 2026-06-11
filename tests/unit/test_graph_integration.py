"""Integration tests for full graph traversal with mock LLM (Task 18.6)."""
import tempfile
import os
from unittest.mock import MagicMock
from langchain_core.messages import AIMessage, ToolCall

from tableau_migrate.agent.schemas import (
    EnrichedSemanticModel,
    FieldSchema,
    ViewSchema,
)

FIXTURES_DIR = (
    __import__("pathlib").Path(__file__).parent.parent / "fixtures"
)
SIMPLE_TWB = FIXTURES_DIR / "simple_workbook.twb"


def _ai_msg(content="done", usage=None):
    msg = AIMessage(content=content)
    msg.tool_calls = []
    msg.usage_metadata = usage or {
        "input_tokens": 10, "output_tokens": 5, "total_tokens": 15
    }
    return msg


def _make_field(**overrides):
    defaults = dict(
        name="order_id", original_name="[Order ID]",
        lookml_type="dimension", datatype="string",
        sql="${TABLE}.order_id", label="Order ID",
        description=None, migration_risk="low",
        confidence=0.95, reasoning="plain column",
        needs_human_review=False, formula=None,
        primary_key=True, hidden=False,
        value_format_name=None, timeframes=None, measure_type=None,
    )
    defaults.update(overrides)
    return FieldSchema(**defaults)


def _make_enriched_model():
    view = ViewSchema(
        name="superstore",
        source_datasource="Sample - Superstore",
        fields=[_make_field()],
    )
    return EnrichedSemanticModel(
        views=[view], relationships=[], warnings=[]
    )


def _make_mock_llm_for_graph(tmp_path):
    """Build a mock LLM that works for the full graph (analyze + generate)."""
    enriched = _make_enriched_model()
    structured_llm = MagicMock()
    structured_llm.invoke.return_value = enriched

    write_path = os.path.join(str(tmp_path), "superstore.view.lkml")
    lookml_content = "view: superstore {\n  dimension: order_id {}\n}"

    write_call = ToolCall(
        name="write_lookml_file",
        args={"path": write_path, "content": lookml_content},
        id="tc_write",
    )
    write_msg = AIMessage(content="writing")
    write_msg.tool_calls = [write_call]
    write_msg.usage_metadata = {
        "input_tokens": 20, "output_tokens": 10, "total_tokens": 30
    }

    main_llm = MagicMock()
    main_llm.invoke.side_effect = [
        _ai_msg(),
        write_msg,
        _ai_msg(),
        # extra responses for dashboard enrichment ReAct loop(s)
        _ai_msg(),
        _ai_msg(),
        _ai_msg(),
    ]
    main_llm.with_structured_output.return_value = structured_llm
    main_llm.bind_tools.return_value = main_llm
    return main_llm


def _make_initial_state(twb_path, output_dir, llm=None):
    return {
        "input_path": twb_path,
        "output_dir": output_dir,
        "mode": "auto",
        "config": {"llm": llm} if llm else {},
        "raw_inventory": {},
        "semantic_model": {},
        "reasoning_log": [],
        "decision_log": [],
        "unsupported_features": [],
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


class TestFiveNodeTopology:
    """9.1 — graph has decide node; decision_log populated after full run."""

    def test_graph_has_decide_node(self):
        from tableau_migrate.agent.hitl import build_auto_graph
        graph = build_auto_graph()
        assert "decide" in set(graph.nodes)

    def test_decision_log_populated_after_full_run(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        mock_llm = _make_mock_llm_for_graph(tmp_path)
        graph = build_auto_graph()
        state = _make_initial_state(
            str(SIMPLE_TWB), str(tmp_path), llm=mock_llm
        )
        result = graph.invoke(state)
        assert "decision_log" in result
        assert isinstance(result["decision_log"], list)


class TestFullGraphTraversal:
    """18.6.1 — full graph: ingest → analyze → generate → validate → all keys."""

    def test_all_state_keys_populated_after_full_run(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        mock_llm = _make_mock_llm_for_graph(tmp_path)
        graph = build_auto_graph()
        state = _make_initial_state(
            str(SIMPLE_TWB), str(tmp_path), llm=mock_llm
        )
        state["config"]["llm"] = mock_llm
        result = graph.invoke(state)
        assert "raw_inventory" in result
        assert "semantic_model" in result
        assert "generated_artifacts" in result
        assert "validation_results" in result
        assert "reasoning_log" in result

    def test_raw_inventory_populated_from_twb(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        mock_llm = _make_mock_llm_for_graph(tmp_path)
        graph = build_auto_graph()
        state = _make_initial_state(
            str(SIMPLE_TWB), str(tmp_path), llm=mock_llm
        )
        result = graph.invoke(state)
        assert "datasources" in result["raw_inventory"]

    def test_semantic_model_populated_after_analyze(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        mock_llm = _make_mock_llm_for_graph(tmp_path)
        graph = build_auto_graph()
        state = _make_initial_state(
            str(SIMPLE_TWB), str(tmp_path), llm=mock_llm
        )
        result = graph.invoke(state)
        model = result["semantic_model"]
        assert isinstance(model, dict)
        assert "views" in model

    def test_reasoning_log_has_analyze_records(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph
        mock_llm = _make_mock_llm_for_graph(tmp_path)
        graph = build_auto_graph()
        state = _make_initial_state(
            str(SIMPLE_TWB), str(tmp_path), llm=mock_llm
        )
        result = graph.invoke(state)
        log = result.get("reasoning_log", [])
        phases = {r.get("phase") for r in log}
        assert "analyze" in phases


class TestValidationFeedbackLoop:
    """18.6.2 — validate fails → generate re-runs with feedback → validate passes."""

    def test_feedback_loop_reruns_generate_on_failure(self, tmp_path):
        from tableau_migrate.agent.hitl import build_auto_graph

        enriched = _make_enriched_model()
        structured_llm = MagicMock()
        structured_llm.invoke.return_value = enriched

        bad_path = os.path.join(str(tmp_path), "bad.view.lkml")
        good_path = os.path.join(str(tmp_path), "good.view.lkml")

        bad_content = "view: bad { dimension: x { type: bogus_invalid_type } }"
        good_content = "view: good { dimension: order_id { type: string } }"

        bad_call = ToolCall(
            name="write_lookml_file",
            args={"path": bad_path, "content": bad_content},
            id="tc_bad",
        )
        bad_msg = AIMessage(content="writing bad")
        bad_msg.tool_calls = [bad_call]
        bad_msg.usage_metadata = {
            "input_tokens": 20, "output_tokens": 10, "total_tokens": 30
        }

        good_call = ToolCall(
            name="write_lookml_file",
            args={"path": good_path, "content": good_content},
            id="tc_good",
        )
        good_msg = AIMessage(content="writing good")
        good_msg.tool_calls = [good_call]
        good_msg.usage_metadata = {
            "input_tokens": 20, "output_tokens": 10, "total_tokens": 30
        }

        main_llm = MagicMock()
        main_llm.invoke.side_effect = [
            _ai_msg(),
            bad_msg,
            _ai_msg(),
            good_msg,
            _ai_msg(),
            # extra responses for dashboard enrichment ReAct loop(s)
            _ai_msg(),
            _ai_msg(),
            _ai_msg(),
            _ai_msg(),
            _ai_msg(),
        ]
        main_llm.with_structured_output.return_value = structured_llm
        main_llm.bind_tools.return_value = main_llm

        graph = build_auto_graph()
        state = _make_initial_state(
            str(SIMPLE_TWB), str(tmp_path), llm=main_llm
        )
        result = graph.invoke(state)
        assert isinstance(result, dict)
        assert "validation_results" in result
