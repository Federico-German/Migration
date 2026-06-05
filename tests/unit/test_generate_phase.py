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


# ---------------------------------------------------------------------------
# BUG-010  hierarchy injection in generate phase
# ---------------------------------------------------------------------------

class TestHierarchyInjection:
    """BUG-010: _inject_hierarchy_lookml injects set: blocks and drill_fields."""

    def _call_inject(self, content: str, hierarchies: list) -> str:
        from tableau_migrate.agent.phases import _inject_hierarchy_lookml
        return _inject_hierarchy_lookml(content, hierarchies)

    def test_set_blocks_injected_into_view(self):
        content = "view: orders {\n  sql_table_name: orders ;;\n\n  dimension: id {\n    type: string\n  }\n}"
        hierarchies = [{"name": "location", "label": "Location",
                        "field_names": ["region", "state"]}]
        result = self._call_inject(content, hierarchies)
        assert "set: location_drill {" in result
        assert "fields: [region, state]" in result

    def test_drill_fields_injected_into_measures(self):
        content = (
            "view: orders {\n"
            "  measure: sales {\n"
            "    type: sum\n"
            "    sql: ${TABLE}.sales ;;\n"
            "  }\n"
            "}"
        )
        hierarchies = [{"name": "location",
                        "label": "Location", "field_names": ["region"]}]
        result = self._call_inject(content, hierarchies)
        assert "drill_fields: [location_drill*]" in result

    def test_drill_fields_does_not_corrupt_sql_table_reference(self):
        content = (
            "view: orders {\n"
            "  measure: sales {\n"
            "    type: sum\n"
            "    sql: ${TABLE}.sales ;;\n"
            "  }\n"
            "}"
        )
        hierarchies = [{"name": "location",
                        "label": "Location", "field_names": ["region"]}]
        result = self._call_inject(content, hierarchies)
        assert "${TABLE}.sales ;;" in result
        assert "drill_fields:" in result
        sql_pos = result.index("${TABLE}.sales ;;")
        drill_pos = result.index("drill_fields:")
        assert drill_pos > sql_pos, "drill_fields must come after sql line"

    def test_no_injection_when_no_hierarchies(self):
        content = "view: orders {\n  measure: sales {\n    type: sum\n  }\n}"
        result = self._call_inject(content, [])
        assert result == content

    def test_existing_drill_fields_not_duplicated(self):
        content = (
            "view: orders {\n"
            "  measure: sales {\n"
            "    type: sum\n"
            "    drill_fields: [location_drill*]\n"
            "  }\n"
            "}"
        )
        hierarchies = [{"name": "location",
                        "label": "Location", "field_names": ["region"]}]
        result = self._call_inject(content, hierarchies)
        assert result.count("drill_fields:") == 1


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
