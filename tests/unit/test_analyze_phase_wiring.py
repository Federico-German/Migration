"""Tests for analyze phase LLM wiring (Task 18.4)."""
from unittest.mock import MagicMock
from langchain_core.messages import AIMessage

from tableau_migrate.agent.schemas import (
    EnrichedSemanticModel,
    FieldSchema,
    ViewSchema,
)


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


def _make_enriched_model(ds_name="Sample - Superstore"):
    view = ViewSchema(
        name="superstore",
        source_datasource=ds_name,
        fields=[_make_field()],
    )
    return EnrichedSemanticModel(
        views=[view], relationships=[], warnings=[]
    )


def _make_mock_llm_with_structured(structured_output):
    """Build a mock LLM where with_structured_output().invoke() returns structured_output."""
    react_llm = MagicMock()
    react_llm.invoke.return_value = _ai_msg("finished")

    structured_llm = MagicMock()
    structured_llm.invoke.return_value = structured_output

    main_llm = MagicMock()
    main_llm.invoke.return_value = _ai_msg("finished")
    main_llm.with_structured_output.return_value = structured_llm
    main_llm.bind_tools.return_value = main_llm
    return main_llm


def _make_state(datasources=None, **overrides):
    if datasources is None:
        datasources = [
            {
                "name": "Sample - Superstore",
                "fields": [
                    {"name": "[Order ID]", "datatype": "string",
                     "role": "dimension"},
                ],
                "calculated_fields": [],
            }
        ]
    base = {
        "input_path": "/fake/workbook.twb",
        "output_dir": "/fake/output",
        "mode": "auto",
        "config": {},
        "raw_inventory": {
            "datasources": datasources,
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


class TestAnalyzeDependencyInjection:
    """18.4.1 — state["config"]["llm"] used when present."""

    def test_uses_llm_from_config_when_present(self):
        from tableau_migrate.agent.phases import run_analyze_phase
        mock_llm = _make_mock_llm_with_structured(_make_enriched_model())
        state = _make_state(config={"llm": mock_llm})
        run_analyze_phase(state)
        assert mock_llm.invoke.called or mock_llm.with_structured_output.called

    def test_does_not_call_build_chat_model_when_llm_in_config(self):
        import tableau_migrate.agent.phases as phases_mod
        from tableau_migrate.agent.phases import run_analyze_phase
        mock_llm = _make_mock_llm_with_structured(_make_enriched_model())

        original = getattr(phases_mod, "build_chat_model", None)
        call_log = []
        phases_mod.build_chat_model = lambda: call_log.append(1) or mock_llm

        try:
            state = _make_state(config={"llm": mock_llm})
            run_analyze_phase(state)
            assert call_log == [], "build_chat_model should not be called"
        finally:
            if original is not None:
                phases_mod.build_chat_model = original
            elif hasattr(phases_mod, "build_chat_model"):
                del phases_mod.build_chat_model


class TestAnalyzePerDatasourceBatching:
    """18.4.2 — 2 datasources → 2 LLM call batches → 2 views in semantic model."""

    def test_two_datasources_produce_two_views(self):
        from tableau_migrate.agent.phases import run_analyze_phase

        ds_a = {"name": "Orders DS", "fields": [
            {"name": "[Order ID]", "datatype": "string", "role": "dimension"}
        ], "calculated_fields": []}
        ds_b = {"name": "Customers DS", "fields": [
            {"name": "[Customer ID]", "datatype": "string",
             "role": "dimension"}
        ], "calculated_fields": []}

        view_a = ViewSchema(
            name="orders_ds",
            source_datasource="Orders DS",
            fields=[_make_field(name="order_id", original_name="[Order ID]")],
        )
        view_b = ViewSchema(
            name="customers_ds",
            source_datasource="Customers DS",
            fields=[_make_field(name="customer_id",
                                original_name="[Customer ID]")],
        )

        models = [
            EnrichedSemanticModel(
                views=[view_a], relationships=[], warnings=[]),
            EnrichedSemanticModel(
                views=[view_b], relationships=[], warnings=[]),
        ]

        structured_llm = MagicMock()
        structured_llm.invoke.side_effect = models

        main_llm = MagicMock()
        main_llm.invoke.return_value = _ai_msg("done")
        main_llm.with_structured_output.return_value = structured_llm
        main_llm.bind_tools.return_value = main_llm

        state = _make_state(
            datasources=[ds_a, ds_b],
            config={"llm": main_llm},
        )
        result = run_analyze_phase(state)
        model = result["semantic_model"]
        views = model.get("views", [])
        assert len(views) == 2


class TestAnalyzeStructuredOutputExtraction:
    """18.4.3 — structured output populates semantic_model in state."""

    def test_semantic_model_contains_views_from_structured_output(self):
        from tableau_migrate.agent.phases import run_analyze_phase
        enriched = _make_enriched_model()
        mock_llm = _make_mock_llm_with_structured(enriched)
        state = _make_state(config={"llm": mock_llm})
        result = run_analyze_phase(state)
        model = result["semantic_model"]
        assert "views" in model
        assert len(model["views"]) >= 1

    def test_semantic_model_is_plain_dict(self):
        from tableau_migrate.agent.phases import run_analyze_phase
        enriched = _make_enriched_model()
        mock_llm = _make_mock_llm_with_structured(enriched)
        state = _make_state(config={"llm": mock_llm})
        result = run_analyze_phase(state)
        assert isinstance(result["semantic_model"], dict)


class TestAnalyzeReasoningRecords:
    """18.4.4 — each datasource gets at least one ReasoningRecord with phase=analyze."""

    def test_reasoning_log_contains_analyze_record(self):
        from tableau_migrate.agent.phases import run_analyze_phase
        enriched = _make_enriched_model()
        mock_llm = _make_mock_llm_with_structured(enriched)
        state = _make_state(config={"llm": mock_llm})
        result = run_analyze_phase(state)
        log = result.get("reasoning_log", [])
        assert len(log) >= 1
        assert all(r.get("phase") == "analyze" for r in log)

    def test_two_datasources_produce_two_reasoning_records(self):
        from tableau_migrate.agent.phases import run_analyze_phase

        ds_a = {"name": "A", "fields": [], "calculated_fields": []}
        ds_b = {"name": "B", "fields": [], "calculated_fields": []}

        v_a = ViewSchema(name="a", source_datasource="A", fields=[])
        v_b = ViewSchema(name="b", source_datasource="B", fields=[])

        structured_llm = MagicMock()
        structured_llm.invoke.side_effect = [
            EnrichedSemanticModel(views=[v_a], relationships=[], warnings=[]),
            EnrichedSemanticModel(views=[v_b], relationships=[], warnings=[]),
        ]
        main_llm = MagicMock()
        main_llm.invoke.return_value = _ai_msg()
        main_llm.with_structured_output.return_value = structured_llm
        main_llm.bind_tools.return_value = main_llm

        state = _make_state(
            datasources=[ds_a, ds_b], config={"llm": main_llm}
        )
        result = run_analyze_phase(state)
        log = result.get("reasoning_log", [])
        assert len(log) >= 2


class TestAnalyzeMalformedOutputFallback:
    """18.4.5 — LLM returns unparseable output → semantic_model has needs_human_review."""

    def test_exception_during_structured_output_uses_baseline(self):
        from tableau_migrate.agent.phases import run_analyze_phase

        structured_llm = MagicMock()
        structured_llm.invoke.side_effect = ValueError("unparseable")

        main_llm = MagicMock()
        main_llm.invoke.return_value = _ai_msg()
        main_llm.with_structured_output.return_value = structured_llm
        main_llm.bind_tools.return_value = main_llm

        state = _make_state(config={"llm": main_llm})
        result = run_analyze_phase(state)
        model = result["semantic_model"]
        # Baseline fallback: model has views (never the empty sentinel)
        assert model.get("views") is not None
        assert len(model["views"]) >= 1
