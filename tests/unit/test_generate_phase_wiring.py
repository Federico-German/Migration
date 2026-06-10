"""Tests for generate phase LLM wiring (Task 18.5)."""
import tempfile
import os
from unittest.mock import MagicMock
from langchain_core.messages import AIMessage, ToolCall


def _mock_llm(responses=None):
    """Mock LLM that routes bind_tools() back to self."""
    mock = MagicMock()
    if responses:
        mock.invoke.side_effect = responses
    else:
        mock.invoke.return_value = _ai_msg()
    mock.bind_tools.return_value = mock
    return mock


def _ai_msg(usage=None):
    msg = AIMessage(content="done")
    msg.tool_calls = []
    msg.usage_metadata = usage or {
        "input_tokens": 10, "output_tokens": 5, "total_tokens": 15
    }
    return msg


def _ai_msg_with_tool_call(path, content, tool_id="tc1"):
    """AIMessage that calls write_lookml_file, followed by a done message."""
    tc = ToolCall(
        name="write_lookml_file",
        args={"path": path, "content": content},
        id=tool_id,
    )
    msg = AIMessage(content="writing file")
    msg.tool_calls = [tc]
    msg.usage_metadata = {
        "input_tokens": 20, "output_tokens": 10, "total_tokens": 30
    }
    return msg


def _make_view(name="orders", source="Sample - Superstore", fields=None):
    if fields is None:
        fields = [
            {
                "name": "order_id",
                "original_name": "[Order ID]",
                "lookml_type": "dimension",
                "sql": "${TABLE}.order_id",
                "label": "Order ID",
                "description": None,
            }
        ]
    return {"name": name, "source_datasource": source, "fields": fields}


def _make_state(views=None, refinement_feedback="", output_dir=None, **overrides):
    if views is None:
        views = [_make_view()]
    if output_dir is None:
        output_dir = "/tmp/lookml_test_output"
    base = {
        "input_path": "/fake/workbook.twb",
        "output_dir": output_dir,
        "mode": "auto",
        "config": {},
        "raw_inventory": {},
        "semantic_model": {"views": views},
        "reasoning_log": [],
        "migration_plan": {},
        "generated_artifacts": {},
        "validation_results": [],
        "needs_refinement": False,
        "refinement_feedback": refinement_feedback,
        "refinement_count": 0,
        "pending_human_decisions": [],
        "human_responses": [],
        "messages": [],
    }
    base.update(overrides)
    return base


class TestGenerateDependencyInjection:
    """18.5.1 — state["config"]["llm"] used when present."""

    def test_uses_llm_from_config(self):
        from tableau_migrate.agent.phases import run_generate_phase
        mock_llm = _mock_llm()
        state = _make_state(config={"llm": mock_llm})
        run_generate_phase(state)
        assert mock_llm.invoke.called

    def test_does_not_call_build_chat_model_when_llm_in_config(self):
        import tableau_migrate.agent.phases as phases_mod
        from tableau_migrate.agent.phases import run_generate_phase
        mock_llm = _mock_llm()
        original = getattr(phases_mod, "build_chat_model", None)
        call_log = []
        phases_mod.build_chat_model = lambda: call_log.append(1) or mock_llm

        try:
            state = _make_state(config={"llm": mock_llm})
            run_generate_phase(state)
            assert call_log == []
        finally:
            if original is not None:
                phases_mod.build_chat_model = original
            elif hasattr(phases_mod, "build_chat_model"):
                del phases_mod.build_chat_model


class TestGeneratePerViewBatching:
    """18.5.2 — each view in semantic model → LLM call."""

    def test_two_views_make_two_react_loops(self):
        from tableau_migrate.agent.phases import run_generate_phase
        mock_llm = _mock_llm()
        views = [_make_view("orders"), _make_view("customers")]
        state = _make_state(views=views, config={"llm": mock_llm})
        run_generate_phase(state)
        assert mock_llm.invoke.call_count >= 2


class TestGenerateArtifactCollection:
    """18.5.3 — write_lookml_file calls captured in generated_artifacts."""

    def test_written_files_appear_in_generated_artifacts(self):
        from tableau_migrate.agent.phases import run_generate_phase
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "orders.view.lkml")
            mock_llm = _mock_llm([
                _ai_msg_with_tool_call(path, "view: orders {}"),
                _ai_msg(),
            ])
            state = _make_state(
                output_dir=tmpdir, config={"llm": mock_llm}
            )
            result = run_generate_phase(state)
            artifacts = result.get("generated_artifacts", {})
            assert path in artifacts
            assert "view: orders" in artifacts[path]
            # _inject_missing_fields adds fields the LLM omitted
            assert "order_id" in artifacts[path]

    def test_generated_artifacts_is_dict(self):
        from tableau_migrate.agent.phases import run_generate_phase
        mock_llm = _mock_llm()
        state = _make_state(config={"llm": mock_llm})
        result = run_generate_phase(state)
        assert isinstance(result["generated_artifacts"], dict)


class TestGenerateUnsupportedFieldExclusion:
    """18.5.4 — unsupported fields skipped or commented in output."""

    def test_unsupported_field_not_emitted_as_plain_lookml(self):
        from tableau_migrate.agent.phases import run_generate_phase
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "orders.view.lkml")
            content = (
                "view: orders {\n"
                "  dimension: order_id { type: string }\n"
                "  # unsupported: running_total\n"
                "}"
            )
            mock_llm = _mock_llm([
                _ai_msg_with_tool_call(path, content, "tc_unsup"),
                _ai_msg(),
            ])
            view = _make_view(fields=[
                {
                    "name": "order_id",
                    "original_name": "[Order ID]",
                    "lookml_type": "dimension",
                    "sql": "${TABLE}.order_id",
                    "label": "Order ID",
                },
                {
                    "name": "running_total",
                    "original_name": "[Running Total]",
                    "lookml_type": "unsupported",
                    "sql": None,
                    "label": "Running Total",
                },
            ])
            state = _make_state(
                views=[view], output_dir=tmpdir,
                config={"llm": mock_llm}
            )
            result = run_generate_phase(state)
            artifacts = result.get("generated_artifacts", {})
            for artifact_content in artifacts.values():
                if "running_total" in artifact_content:
                    assert "unsupported" in artifact_content.lower() \
                        or "#" in artifact_content


class TestGenerateRefinementFeedback:
    """18.5.5 — refinement_feedback included in LLM user message."""

    def test_refinement_feedback_in_user_message(self):
        from tableau_migrate.agent.phases import run_generate_phase
        mock_llm = _mock_llm()
        state = _make_state(
            refinement_feedback="Fix missing ;; terminators.",
            config={"llm": mock_llm},
        )
        run_generate_phase(state)
        call_args = mock_llm.invoke.call_args_list[0][0][0]
        messages_text = " ".join(
            getattr(m, "content", "") for m in call_args
        )
        assert "Fix missing ;; terminators." in messages_text

    def test_empty_feedback_not_in_message(self):
        from tableau_migrate.agent.phases import run_generate_phase
        mock_llm = _mock_llm()
        state = _make_state(
            refinement_feedback="",
            config={"llm": mock_llm},
        )
        run_generate_phase(state)
        call_args = mock_llm.invoke.call_args_list[0][0][0]
        messages_text = " ".join(
            getattr(m, "content", "") for m in call_args
        )
        assert "Refinement feedback" not in messages_text


class TestGenerateReasoningRecords:
    """18.5.6 — each view gets a ReasoningRecord with phase=generate."""

    def test_reasoning_log_contains_generate_record(self):
        from tableau_migrate.agent.phases import run_generate_phase
        mock_llm = _mock_llm()
        state = _make_state(config={"llm": mock_llm})
        result = run_generate_phase(state)
        log = result.get("reasoning_log", [])
        assert len(log) >= 1
        assert all(r.get("phase") == "generate" for r in log)

    def test_two_views_produce_two_reasoning_records(self):
        from tableau_migrate.agent.phases import run_generate_phase
        mock_llm = _mock_llm()
        views = [_make_view("orders"), _make_view("customers")]
        state = _make_state(views=views, config={"llm": mock_llm})
        result = run_generate_phase(state)
        log = result.get("reasoning_log", [])
        assert len(log) >= 2
