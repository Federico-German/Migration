"""Tests for _enrich_descriptions wiring in run_analyze_phase (Tasks 5.1–6.1)."""
from unittest.mock import MagicMock, patch

from langchain_core.messages import AIMessage

from tableau_migrate.agent.schemas import FieldSchema


def _ai_msg(usage=None):
    msg = AIMessage(content="done")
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


def _make_state(**overrides):
    base = {
        "input_path": "/fake/workbook.twb",
        "output_dir": "/fake/output",
        "mode": "auto",
        "config": {},
        "raw_inventory": {
            "datasources": [
                {
                    "name": "Sample - Superstore",
                    "fields": [
                        {"name": "[Order ID]", "datatype": "string",
                         "role": "dimension"},
                        {"name": "[Sales]", "datatype": "real",
                         "role": "measure"},
                    ],
                    "calculated_fields": [],
                }
            ],
            "worksheets": [],
            "warnings": [],
        },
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
    base.update(overrides)
    return base


def _make_no_description_llm():
    """LLM whose ReAct loop returns nothing, leaving all fields undescribed."""
    llm = MagicMock()
    llm.invoke.return_value = _ai_msg()
    llm.bind_tools.return_value = llm
    llm.with_structured_output.return_value = MagicMock()
    return llm


class TestEnrichDescriptionsCalledFromAnalyzePhase:
    """5.1 — _enrich_descriptions called after ReAct, fields receive descriptions."""

    def test_enrich_descriptions_called_when_fields_undescribed(self):
        from tableau_migrate.agent.phases import run_analyze_phase

        llm = _make_no_description_llm()
        state = _make_state(config={"llm": llm})

        desc_map = {"order_id": "Unique order ID", "sales": "Total sales"}

        with patch(
            "tableau_migrate.agent.phases._enrich_descriptions",
            return_value=desc_map,
        ) as mock_enrich:
            run_analyze_phase(state)
            assert mock_enrich.called

    def test_enrich_descriptions_results_applied_to_fields(self):
        from tableau_migrate.agent.phases import run_analyze_phase

        llm = _make_no_description_llm()
        state = _make_state(config={"llm": llm})

        desc_map = {"order_id": "Unique order identifier"}

        with patch(
            "tableau_migrate.agent.phases._enrich_descriptions",
            return_value=desc_map,
        ):
            result = run_analyze_phase(state)

        views = result["semantic_model"]["views"]
        all_fields = [f for v in views for f in v["fields"]]
        described = [f for f in all_fields if f["name"] == "order_id"]
        assert len(described) >= 1
        assert described[0]["description"] == "Unique order identifier"


class TestReActDescriptionsNotOverwritten:
    """5.2 — ReAct-provided descriptions not overwritten by batch pass."""

    def test_react_description_preserved_over_batch(self):
        from langchain_core.messages import ToolCall
        from tableau_migrate.agent.phases import run_analyze_phase

        react_description = "High-quality ReAct description for order_id"

        enriched_payload = {
            "views": [{
                "name": "sample_superstore",
                "source_datasource": "Sample - Superstore",
                "fields": [
                    {
                        "name": "order_id",
                        "original_name": "[Order ID]",
                        "lookml_type": "dimension",
                        "datatype": "string",
                        "sql": "${TABLE}.order_id",
                        "label": "Order ID",
                        "description": react_description,
                        "migration_risk": "low",
                        "confidence": 0.95,
                        "reasoning": "plain column",
                        "needs_human_review": False,
                        "formula": None,
                        "primary_key": True,
                        "hidden": False,
                        "value_format_name": None,
                        "timeframes": None,
                        "measure_type": None,
                    },
                    {
                        "name": "sales",
                        "original_name": "[Sales]",
                        "lookml_type": "measure",
                        "datatype": "real",
                        "sql": "${TABLE}.sales",
                        "label": "Sales",
                        "description": None,
                        "migration_risk": "low",
                        "confidence": 0.95,
                        "reasoning": "measure",
                        "needs_human_review": False,
                        "formula": None,
                        "primary_key": False,
                        "hidden": False,
                        "value_format_name": None,
                        "timeframes": None,
                        "measure_type": "sum",
                    },
                ],
            }],
            "relationships": [],
            "warnings": [],
        }

        tc = ToolCall(
            name="update_semantic_model",
            args={"model": enriched_payload},
            id="tc1",
        )
        msg_with_tool = AIMessage(content="updating")
        msg_with_tool.tool_calls = [tc]
        msg_with_tool.usage_metadata = {
            "input_tokens": 10, "output_tokens": 5, "total_tokens": 15
        }

        llm = MagicMock()
        llm.invoke.side_effect = [msg_with_tool, _ai_msg()]
        llm.bind_tools.return_value = llm
        llm.with_structured_output.return_value = MagicMock()

        batch_override = {
            "order_id": "OVERWRITE ATTEMPT", "sales": "Total sales"}

        with patch(
            "tableau_migrate.agent.phases._enrich_descriptions",
            return_value=batch_override,
        ):
            state = _make_state(config={"llm": llm})
            result = run_analyze_phase(state)

        views = result["semantic_model"]["views"]
        all_fields = [f for v in views for f in v["fields"]]
        order_fields = [f for f in all_fields if f["name"] == "order_id"]
        assert len(order_fields) >= 1
        assert order_fields[0]["description"] == react_description, (
            "ReAct description should not be overwritten by batch pass"
        )


class TestEnrichDescriptionsTokenTracking:
    """6.1 — reasoning record includes description enrichment token usage and coverage."""

    def test_reasoning_record_has_description_token_usage(self):
        from tableau_migrate.agent.phases import run_analyze_phase

        llm = _make_no_description_llm()
        state = _make_state(config={"llm": llm})

        desc_map = {"order_id": "Order identifier"}

        with patch(
            "tableau_migrate.agent.phases._enrich_descriptions",
            return_value=desc_map,
        ):
            with patch(
                "tableau_migrate.agent.phases._get_enrich_token_usage",
                return_value={
                    "input_tokens": 500,
                    "output_tokens": 100,
                    "total_tokens": 600,
                },
            ):
                result = run_analyze_phase(state)

        log = result["reasoning_log"]
        assert len(log) >= 1
        record = log[0]
        token_usage = record.get("token_usage", {})
        assert token_usage.get("input_tokens", 0) > 0
        assert token_usage.get("output_tokens", 0) > 0

    def test_reasoning_record_mentions_coverage(self):
        from tableau_migrate.agent.phases import run_analyze_phase

        llm = _make_no_description_llm()
        state = _make_state(config={"llm": llm})

        desc_map = {"order_id": "Order identifier"}

        with patch(
            "tableau_migrate.agent.phases._enrich_descriptions",
            return_value=desc_map,
        ):
            result = run_analyze_phase(state)

        log = result["reasoning_log"]
        assert len(log) >= 1
        record = log[0]
        chain = record.get("reasoning_chain", [])
        chain_text = " ".join(chain).lower()
        assert (
            "description" in chain_text
            or "coverage" in chain_text
            or "described" in chain_text
        )
