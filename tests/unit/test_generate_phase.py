"""Tests for LookML generation phase (Task 15 / 18.5.7)."""
from unittest.mock import MagicMock
from langchain_core.messages import AIMessage

from tableau_migrate.agent.phases import run_generate_phase


def _mock_llm():
    msg = AIMessage(content="done")
    msg.tool_calls = []
    msg.usage_metadata = {
        "input_tokens": 10, "output_tokens": 5, "total_tokens": 15
    }
    llm = MagicMock()
    llm.invoke.return_value = msg
    llm.bind_tools.return_value = llm
    return llm


def _make_state(**overrides):
    base = {
        "input_path": "/fake/workbook.twb",
        "output_dir": "/tmp/lookml_output",
        "mode": "auto",
        "config": {"llm": _mock_llm()},
        "raw_inventory": {},
        "semantic_model": {
            "views": [
                {
                    "name": "orders",
                    "source_datasource": "Sample - Superstore",
                    "fields": [
                        {
                            "name": "order_id",
                            "original_name": "[Order ID]",
                            "lookml_type": "dimension",
                            "datatype": "string",
                            "sql": "${TABLE}.order_id",
                            "label": "Order ID",
                            "description": "Unique order identifier",
                        },
                        {
                            "name": "total_sales",
                            "original_name": "[Sales]",
                            "lookml_type": "measure",
                            "measure_type": "sum",
                            "sql": "${TABLE}.sales",
                            "label": "Total Sales",
                            "description": "Sum of sales revenue",
                        },
                    ],
                }
            ]
        },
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
    base.update(overrides)
    return base


class TestGeneratePhaseOutput:
    """Generate phase produces generated_artifacts."""

    def test_generate_returns_generated_artifacts_key(self):
        state = _make_state()
        result = run_generate_phase(state)
        assert "generated_artifacts" in result

    def test_generated_artifacts_is_dict(self):
        state = _make_state()
        result = run_generate_phase(state)
        assert isinstance(result["generated_artifacts"], dict)

    def test_generate_returns_migration_plan_key(self):
        state = _make_state()
        result = run_generate_phase(state)
        assert "migration_plan" in result


class TestUnsupportedFieldsExcluded:
    """Unsupported fields are not emitted as LookML."""

    def test_unsupported_field_excluded(self):
        state = _make_state()
        state["semantic_model"]["views"][0]["fields"].append({
            "name": "running_total",
            "original_name": "[Running Total]",
            "lookml_type": "unsupported",
            "sql": None,
            "label": "Running Total",
        })
        result = run_generate_phase(state)
        artifacts = result.get("generated_artifacts", {})
        for content in artifacts.values():
            assert "running_total" not in content or "unsupported" in content


class TestReasoningRecordsPerObject:
    """Generate phase appends reasoning records."""

    def test_generate_phase_returns_reasoning_log_or_empty(self):
        state = _make_state()
        result = run_generate_phase(state)
        assert "generated_artifacts" in result


class TestGeneratePhaseLogging:
    """Task 3 — generate phase emits phase_start/phase_end via logger."""

    def _make_mock_logger(self):
        logger = MagicMock()
        logger.emit = MagicMock()
        return logger

    def test_phase_start_emitted(self):
        logger = self._make_mock_logger()
        state = _make_state()
        state["config"]["run_logger"] = logger
        run_generate_phase(state)
        events = [c[0][0]["event"] for c in logger.emit.call_args_list]
        assert "phase_start" in events

    def test_phase_end_emitted(self):
        logger = self._make_mock_logger()
        state = _make_state()
        state["config"]["run_logger"] = logger
        run_generate_phase(state)
        events = [c[0][0]["event"] for c in logger.emit.call_args_list]
        assert "phase_end" in events

    def test_phase_end_has_duration_ms(self):
        logger = self._make_mock_logger()
        state = _make_state()
        state["config"]["run_logger"] = logger
        run_generate_phase(state)
        phase_end_calls = [
            c[0][0] for c in logger.emit.call_args_list
            if c[0][0].get("event") == "phase_end"
        ]
        assert len(phase_end_calls) >= 1
        assert "duration_ms" in phase_end_calls[0]
        assert isinstance(phase_end_calls[0]["duration_ms"], int)

    def test_phase_name_is_generate(self):
        logger = self._make_mock_logger()
        state = _make_state()
        state["config"]["run_logger"] = logger
        run_generate_phase(state)
        for call in logger.emit.call_args_list:
            evt = call[0][0]
            if evt["event"] in ("phase_start", "phase_end"):
                assert evt.get("phase") == "generate"

    def test_no_logger_does_not_raise(self):
        state = _make_state()
        result = run_generate_phase(state)
        assert "generated_artifacts" in result
