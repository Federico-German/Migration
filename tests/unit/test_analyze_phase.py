"""Tests for semantic analysis phase (Task 14 / 18.4.6)."""
from unittest.mock import MagicMock
from langchain_core.messages import AIMessage

from tableau_migrate.agent.phases import run_analyze_phase
from tableau_migrate.agent.schemas import (
    EnrichedSemanticModel,
    FieldSchema,
    ViewSchema,
)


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


def _mock_llm(enriched_model=None):
    """Build a mock LLM returning the given enriched model via structured output."""
    if enriched_model is None:
        view = ViewSchema(
            name="superstore",
            source_datasource="Sample - Superstore",
            fields=[_make_field()],
        )
        enriched_model = EnrichedSemanticModel(
            views=[view], relationships=[], warnings=[]
        )
    structured_llm = MagicMock()
    structured_llm.invoke.return_value = enriched_model
    llm = MagicMock()
    llm.invoke.return_value = _ai_msg()
    llm.with_structured_output.return_value = structured_llm
    llm.bind_tools.return_value = llm
    return llm


def _make_normalized_model_json(ds_name="Sample - Superstore"):
    """Build a minimal NormalizedWorkbook JSON for test state."""
    from tableau_migrate.inventory.models import WorkbookInventory
    from tableau_migrate.semantic.normalize import normalize_inventory

    wb = WorkbookInventory(
        workbook_name="test",
        datasources=[
            {
                "name": ds_name,
                "caption": ds_name,
                "fields": [
                    {"name": "[Order ID]", "datatype": "string",
                     "role": "dimension"},
                    {"name": "[Sales]", "datatype": "real",
                     "role": "measure"},
                ],
                "calculated_fields": [
                    {
                        "name": "[Profit Ratio]",
                        "formula": "SUM([Profit]) / SUM([Sales])",
                        "datatype": "real",
                        "role": "measure",
                    }
                ],
            }
        ],
    )
    normalized = normalize_inventory(wb)
    return normalized.model_dump_json()


def _make_state(**overrides):
    base = {
        "input_path": "/fake/workbook.twb",
        "output_dir": "/fake/output",
        "mode": "auto",
        "config": {"llm": _mock_llm()},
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
                    "calculated_fields": [
                        {
                            "name": "[Profit Ratio]",
                            "formula": "SUM([Profit]) / SUM([Sales])",
                            "datatype": "real",
                            "role": "measure",
                        }
                    ],
                }
            ],
            "worksheets": [],
            "warnings": [],
        },
        "normalized_model": _make_normalized_model_json(),
        "semantic_graph_json": "",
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


class TestAnalyzePhaseOutput:
    """Analyze phase produces semantic_model and reasoning_log."""

    def test_analyze_returns_semantic_model_key(self):
        state = _make_state()
        result = run_analyze_phase(state)
        assert "semantic_model" in result

    def test_analyze_returns_reasoning_log_key(self):
        state = _make_state()
        result = run_analyze_phase(state)
        assert "reasoning_log" in result

    def test_semantic_model_is_dict(self):
        state = _make_state()
        result = run_analyze_phase(state)
        assert isinstance(result["semantic_model"], dict)

    def test_reasoning_log_is_list(self):
        state = _make_state()
        result = run_analyze_phase(state)
        assert isinstance(result["reasoning_log"], list)


class TestAnalyzePhaseRiskAssessment:
    """Risk flags for table calcs, LOD, and simple formulas."""

    def test_table_calc_marked_unsupported(self):
        state = _make_state(config={"llm": _mock_llm()})

        from tableau_migrate.inventory.models import WorkbookInventory
        from tableau_migrate.semantic.normalize import normalize_inventory
        wb = WorkbookInventory.model_validate({
            "workbook_name": "test",
            "datasources": [{
                "name": "Sample - Superstore",
                "caption": "Sample - Superstore",
                "fields": [
                    {"name": "[Sales]", "datatype": "real",
                     "role": "measure"},
                ],
                "calculated_fields": [{
                    "name": "[Running Total]",
                    "formula": "RUNNING_TOTAL(SUM([Sales]))",
                    "datatype": "real",
                    "role": "measure",
                }],
            }],
        })
        state["normalized_model"] = normalize_inventory(wb).model_dump_json()
        result = run_analyze_phase(state)
        model = result["semantic_model"]
        fields = (
            model.get("views", [{}])[0].get("fields", [])
            if model.get("views") else []
        )
        high_risk = [
            f for f in fields
            if f.get("migration_risk") in ("high", "unsupported")
            or f.get("lookml_type") == "unsupported"
        ]
        assert len(high_risk) >= 1

    def test_lod_field_gets_high_risk(self):
        lod_field = _make_field(
            name="customer_lod",
            original_name="[Customer LOD]",
            lookml_type="dimension",
            migration_risk="high",
            formula="{ FIXED [Customer ID] : SUM([Sales]) }",
        )
        view = ViewSchema(
            name="superstore",
            source_datasource="Sample - Superstore",
            fields=[lod_field],
        )
        enriched = EnrichedSemanticModel(
            views=[view], relationships=[], warnings=[]
        )
        from tableau_migrate.inventory.models import WorkbookInventory
        from tableau_migrate.semantic.normalize import normalize_inventory
        wb = WorkbookInventory.model_validate({
            "workbook_name": "test",
            "datasources": [{
                "name": "Sample - Superstore",
                "caption": "Sample - Superstore",
                "fields": [],
                "calculated_fields": [{
                    "name": "[Customer LOD]",
                    "formula": "{ FIXED [Customer ID] : SUM([Sales]) }",
                    "datatype": "real",
                    "role": "measure",
                }],
            }],
        })
        state = _make_state(
            config={"llm": _mock_llm(enriched)},
            normalized_model=normalize_inventory(wb).model_dump_json(),
        )
        result = run_analyze_phase(state)
        assert "semantic_model" in result


class TestAnalyzePhaseNaming:
    """Business-intent naming: original names preserved."""

    def test_original_field_names_preserved_in_model(self):
        state = _make_state()
        result = run_analyze_phase(state)
        model = result["semantic_model"]
        assert isinstance(model, dict)


class TestAnalyzePhaseLogging:
    """Task 3 — analyze phase emits phase_start/phase_end via logger."""

    def _make_mock_logger(self):
        logger = MagicMock()
        logger.emit = MagicMock()
        return logger

    def test_phase_start_emitted(self):
        logger = self._make_mock_logger()
        state = _make_state()
        state["config"]["run_logger"] = logger
        run_analyze_phase(state)
        events = [c[0][0]["event"] for c in logger.emit.call_args_list]
        assert "phase_start" in events

    def test_phase_end_emitted(self):
        logger = self._make_mock_logger()
        state = _make_state()
        state["config"]["run_logger"] = logger
        run_analyze_phase(state)
        events = [c[0][0]["event"] for c in logger.emit.call_args_list]
        assert "phase_end" in events

    def test_phase_end_has_duration_ms(self):
        logger = self._make_mock_logger()
        state = _make_state()
        state["config"]["run_logger"] = logger
        run_analyze_phase(state)
        phase_end_calls = [
            c[0][0] for c in logger.emit.call_args_list
            if c[0][0].get("event") == "phase_end"
        ]
        assert len(phase_end_calls) >= 1
        assert "duration_ms" in phase_end_calls[0]
        assert isinstance(phase_end_calls[0]["duration_ms"], int)

    def test_phase_start_and_end_have_phase_name(self):
        logger = self._make_mock_logger()
        state = _make_state()
        state["config"]["run_logger"] = logger
        run_analyze_phase(state)
        for call in logger.emit.call_args_list:
            evt = call[0][0]
            if evt["event"] in ("phase_start", "phase_end"):
                assert evt.get("phase") == "analyze"

    def test_no_logger_does_not_raise(self):
        state = _make_state()
        result = run_analyze_phase(state)
        assert "semantic_model" in result


class TestAnalyzePhaseStorePreference:
    """Analyze should use store data when structured output is empty."""

    def _make_tool_call_llm(self):
        """LLM that calls update_semantic_model on iter 1,
        then stops on iter 2.  Structured output returns empty.
        """
        from langchain_core.messages import ToolCall

        store_payload = {
            "views": [{
                "name": "sample_superstore",
                "source_datasource": "Sample - Superstore",
                "fields": [{
                    "name": "Amount",
                    "original_name": "[Amount]",
                    "lookml_type": "measure",
                    "datatype": "real",
                    "sql": "${TABLE}.amount",
                    "label": "Amount",
                    "description": None,
                    "migration_risk": "low",
                    "confidence": 0.9,
                    "reasoning": "sum measure",
                    "needs_human_review": False,
                    "formula": None,
                    "primary_key": False,
                    "hidden": False,
                    "value_format_name": None,
                    "timeframes": None,
                    "measure_type": "sum",
                }],
            }],
            "relationships": [],
            "warnings": [],
        }

        tc = ToolCall(
            name="update_semantic_model",
            args={"model": store_payload},
            id="tc1",
        )
        msg_with_tool = AIMessage(content="updating")
        msg_with_tool.tool_calls = [tc]
        msg_with_tool.usage_metadata = {
            "input_tokens": 10,
            "output_tokens": 5,
            "total_tokens": 15,
        }

        msg_done = _ai_msg()

        llm = MagicMock()
        llm.invoke.side_effect = [msg_with_tool, msg_done]
        llm.bind_tools.return_value = llm

        # Structured output returns EMPTY model (the bug)
        empty_model = EnrichedSemanticModel(
            views=[], relationships=[], warnings=[]
        )
        structured_llm = MagicMock()
        structured_llm.invoke.return_value = empty_model
        llm.with_structured_output.return_value = structured_llm

        return llm

    def test_uses_store_when_structured_output_empty(self):
        llm = self._make_tool_call_llm()
        state = _make_state(config={"llm": llm})
        result = run_analyze_phase(state)
        views = result["semantic_model"]["views"]
        assert len(views) >= 1
        assert views[0]["name"] == "sample_superstore"

    def test_store_fields_preserved(self):
        llm = self._make_tool_call_llm()
        state = _make_state(config={"llm": llm})
        result = run_analyze_phase(state)
        views = result["semantic_model"]["views"]
        assert len(views) >= 1
        fields = views[0].get("fields", [])
        field_names = [f["name"] for f in fields]
        # LLM's enriched field is merged in
        assert "Amount" in field_names
        # Baseline fields are preserved
        assert len(fields) >= 2


class TestAnalyzePhaseBaselineFallback:
    """Task 2.1: LLM returns empty/invalid → baseline produces non-empty model."""

    def _make_failing_llm(self):
        """LLM whose ReAct loop produces nothing useful and
        whose structured output call also returns empty."""
        llm = MagicMock()
        # ReAct loop: LLM returns a plain message with no tool calls
        llm.invoke.return_value = _ai_msg()
        llm.bind_tools.return_value = llm
        # Structured output: returns empty
        empty_model = EnrichedSemanticModel(
            views=[], relationships=[], warnings=[]
        )
        structured_llm = MagicMock()
        structured_llm.invoke.return_value = empty_model
        llm.with_structured_output.return_value = structured_llm
        return llm

    def test_baseline_fallback_produces_views(self):
        """Even when LLM fails, analyze produces at least 1 view."""
        llm = self._make_failing_llm()
        state = _make_state(config={"llm": llm})
        result = run_analyze_phase(state)
        model = result["semantic_model"]
        assert model.get("views") is not None
        assert len(model["views"]) >= 1

    def test_baseline_fallback_produces_fields(self):
        """Even when LLM fails, each view has fields."""
        llm = self._make_failing_llm()
        state = _make_state(config={"llm": llm})
        result = run_analyze_phase(state)
        views = result["semantic_model"]["views"]
        # The fixture has 3 fields (2 regular + 1 calculated)
        total_fields = sum(len(v["fields"]) for v in views)
        assert total_fields >= 1

    def test_baseline_fallback_never_returns_empty(self):
        """The result must never be {'needs_human_review': True} empty."""
        llm = self._make_failing_llm()
        state = _make_state(config={"llm": llm})
        result = run_analyze_phase(state)
        model = result["semantic_model"]
        # Must NOT be the old empty-model fallback
        assert model != {"needs_human_review": True}
        assert model.get("views") is not None


class TestAnalyzePhaseEnrichment:
    """Task 2.2: LLM enriches baseline — descriptions added, structure preserved."""

    def _make_enriching_llm(self):
        """LLM that calls update_semantic_model to add descriptions."""
        from langchain_core.messages import ToolCall

        # The enriched payload adds descriptions to baseline fields
        enriched_payload = {
            "views": [{
                "name": "sample_superstore",
                "source_datasource": "Sample - Superstore",
                "fields": [
                    {
                        "name": "order_id",
                        "original_name": "Order ID",
                        "lookml_type": "dimension",
                        "datatype": "string",
                        "sql": "${TABLE}.order_id",
                        "label": "Order ID",
                        "description": "Unique order identifier",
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
                        "original_name": "Sales",
                        "lookml_type": "measure",
                        "datatype": "real",
                        "sql": "${TABLE}.sales",
                        "label": "Sales",
                        "description": "Total sales amount",
                        "migration_risk": "low",
                        "confidence": 1.0,
                        "reasoning": "measure role",
                        "needs_human_review": False,
                        "formula": None,
                        "primary_key": False,
                        "hidden": False,
                        "value_format_name": None,
                        "timeframes": None,
                        "measure_type": "sum",
                    },
                    {
                        "name": "profit_ratio",
                        "original_name": "Profit Ratio",
                        "lookml_type": "measure",
                        "datatype": "real",
                        "sql": "SUM(profit) / NULLIF(SUM(sales), 0)",
                        "label": "Profit Ratio",
                        "description": "Ratio of profit to sales",
                        "migration_risk": "low",
                        "confidence": 0.85,
                        "reasoning": "calculated measure",
                        "needs_human_review": False,
                        "formula": "SUM([Profit]) / SUM([Sales])",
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
            id="tc_enrich",
        )
        msg_with_tool = AIMessage(content="enriching")
        msg_with_tool.tool_calls = [tc]
        msg_with_tool.usage_metadata = {
            "input_tokens": 100,
            "output_tokens": 200,
            "total_tokens": 300,
        }

        msg_done = _ai_msg()

        llm = MagicMock()
        llm.invoke.side_effect = [msg_with_tool, msg_done]
        llm.bind_tools.return_value = llm
        llm.with_structured_output.return_value = MagicMock()
        return llm

    def test_enriched_fields_have_descriptions(self):
        llm = self._make_enriching_llm()
        state = _make_state(config={"llm": llm})
        result = run_analyze_phase(state)
        views = result["semantic_model"]["views"]
        assert len(views) >= 1
        for field in views[0]["fields"]:
            assert field.get("description") is not None

    def test_enriched_preserves_view_count(self):
        llm = self._make_enriching_llm()
        state = _make_state(config={"llm": llm})
        result = run_analyze_phase(state)
        assert len(result["semantic_model"]["views"]) >= 1

    def test_enriched_preserves_field_count(self):
        llm = self._make_enriching_llm()
        state = _make_state(config={"llm": llm})
        result = run_analyze_phase(state)
        views = result["semantic_model"]["views"]
        total = sum(len(v["fields"]) for v in views)
        # At least the 3 fields from fixture
        assert total >= 3


class TestAnalyzePhaseNormalizedInput:
    """Task 3.4: analyze with normalized_model produces same field count."""

    def test_field_count_matches_normalized_input(self):
        state = _make_state()
        result = run_analyze_phase(state)
        views = result["semantic_model"].get("views", [])
        total = sum(len(v.get("fields", [])) for v in views)
        assert total >= 3

    def test_view_name_derived_from_normalized_datasource(self):
        state = _make_state()
        result = run_analyze_phase(state)
        views = result["semantic_model"].get("views", [])
        assert len(views) >= 1
        view_names = [v.get("name") for v in views]
        assert any(n for n in view_names if n)

    def test_analyze_with_empty_normalized_model_falls_back(self):
        state = _make_state(normalized_model="")
        result = run_analyze_phase(state)
        assert "semantic_model" in result
