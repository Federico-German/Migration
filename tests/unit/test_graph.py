"""Tests for the LangGraph StateGraph core agent (Task 11)."""
from unittest.mock import patch

from tableau_migrate.agent.graph import build_graph, MAX_REFINEMENT_RETRIES
from tableau_migrate.agent.state import MigrationState


class TestStopAfterConditionalEdge:
    """stop_after='analyze' routes to END; absent stop_after routes to generate."""

    def test_stop_after_analyze_routes_to_end(self):
        from tableau_migrate.agent.graph import should_stop_after

        state = {"config": {"stop_after": "analyze"}}
        result = should_stop_after(state)
        assert result == "end"

    def test_no_stop_after_routes_to_generate(self):
        from tableau_migrate.agent.graph import should_stop_after

        state = {"config": {}}
        result = should_stop_after(state)
        assert result == "generate"

    def test_missing_config_routes_to_generate(self):
        from tableau_migrate.agent.graph import should_stop_after

        state = {}
        result = should_stop_after(state)
        assert result == "generate"

    def test_stop_after_other_value_routes_to_generate(self):
        from tableau_migrate.agent.graph import should_stop_after

        state = {"config": {"stop_after": "generate"}}
        result = should_stop_after(state)
        assert result == "generate"


class TestGraphConstruction:
    """Graph has five phase nodes with correct edges."""

    def test_graph_has_five_nodes(self):
        graph = build_graph()
        node_names = set(graph.nodes)
        assert "ingest" in node_names
        assert "analyze" in node_names
        assert "decide" in node_names
        assert "generate" in node_names
        assert "validate" in node_names

    def test_graph_has_decide_node(self):
        graph = build_graph()
        assert "decide" in set(graph.nodes)

    def test_graph_compiles_without_error(self):
        graph = build_graph()
        assert graph is not None

    def test_max_refinement_retries_is_bounded(self):
        assert MAX_REFINEMENT_RETRIES >= 1
        assert MAX_REFINEMENT_RETRIES <= 5


class TestDecideNodeTopology:
    """5.1-5.3 — decide node sits between analyze and generate."""

    def test_should_stop_after_is_used_after_decide_not_analyze(self):
        from tableau_migrate.agent.graph import should_stop_after
        state = {"config": {"stop_after": "analyze"}}
        assert should_stop_after(state) == "end"

    def test_stop_after_analyze_ends_after_decide(self):
        from unittest.mock import patch, MagicMock
        from tableau_migrate.agent.graph import build_graph

        call_order = []

        def fake_ingest(state):
            call_order.append("ingest")
            return {"raw_inventory": {}, "normalized_model": "", "semantic_graph_json": ""}

        def fake_analyze(state):
            call_order.append("analyze")
            return {"semantic_model": {"views": []}, "reasoning_log": []}

        def fake_decide(state):
            call_order.append("decide")
            return {"decision_log": [], "unsupported_features": [], "warnings": {"decide": []}}

        with patch("tableau_migrate.agent.graph.run_ingest_phase", fake_ingest), \
                patch("tableau_migrate.agent.graph.run_analyze_phase", fake_analyze), \
                patch("tableau_migrate.agent.graph.run_decide_phase", fake_decide):
            graph = build_graph()
            initial_state = {
                "input_path": "/fake/workbook.twb",
                "output_dir": "/fake/output",
                "mode": "auto",
                "config": {"stop_after": "analyze"},
                "raw_inventory": {},
                "normalized_model": "",
                "semantic_graph_json": "",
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
            graph.invoke(initial_state)

        assert "ingest" in call_order
        assert "analyze" in call_order
        assert "decide" in call_order
        assert "generate" not in call_order


def _make_ingest_state(**overrides) -> dict:
    """Helper: minimal state dict for ingest phase tests."""
    base = {
        "input_path": "/fake/workbook.twb",
        "output_dir": "/fake/output",
        "mode": "auto",
        "config": {},
        "raw_inventory": {},
        "normalized_model": "",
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


_FAKE_INVENTORY = {
    "datasources": [{"name": "Orders", "fields": [], "calculated_fields": []}],
    "worksheets": [],
    "warnings": [],
    "workbook_name": "fake",
}


class TestIngestPhase:
    """Ingest phase calls read_twb_file and populates raw_inventory."""

    def test_ingest_populates_raw_inventory(self):
        from tableau_migrate.agent.phases import run_ingest_phase

        state = _make_ingest_state()
        with patch(
            "tableau_migrate.agent.phases.read_twb_file",
            return_value=_FAKE_INVENTORY,
        ):
            result = run_ingest_phase(state)

        assert "raw_inventory" in result
        assert "datasources" in result["raw_inventory"]

    def test_ingest_returns_normalized_model_json(self):
        from tableau_migrate.agent.phases import run_ingest_phase
        import json

        state = _make_ingest_state()
        with patch(
            "tableau_migrate.agent.phases.read_twb_file",
            return_value=_FAKE_INVENTORY,
        ):
            result = run_ingest_phase(state)

        assert "normalized_model" in result
        assert isinstance(result["normalized_model"], str)
        parsed = json.loads(result["normalized_model"])
        assert "datasources" in parsed

    def test_ingest_returns_semantic_graph_json(self):
        from tableau_migrate.agent.phases import run_ingest_phase
        import json

        state = _make_ingest_state()
        with patch(
            "tableau_migrate.agent.phases.read_twb_file",
            return_value=_FAKE_INVENTORY,
        ):
            result = run_ingest_phase(state)

        assert "semantic_graph_json" in result
        assert isinstance(result["semantic_graph_json"], str)
        parsed = json.loads(result["semantic_graph_json"])
        assert "nodes" in parsed
        assert "edges" in parsed

    def test_ingest_normalized_datasource_count_matches_raw(self):
        from tableau_migrate.agent.phases import run_ingest_phase
        import json

        fake_inv = {
            "datasources": [
                {"name": "DS1", "fields": [], "calculated_fields": []},
                {"name": "DS2", "fields": [], "calculated_fields": []},
            ],
            "worksheets": [],
            "warnings": [],
            "workbook_name": "multi_ds",
        }
        state = _make_ingest_state()
        with patch(
            "tableau_migrate.agent.phases.read_twb_file",
            return_value=fake_inv,
        ):
            result = run_ingest_phase(state)

        raw_count = len(result["raw_inventory"]["datasources"])
        norm = json.loads(result["normalized_model"])
        norm_count = len(norm["datasources"])
        assert raw_count == norm_count

    def test_ingest_error_stored_in_inventory(self):
        from tableau_migrate.agent.phases import run_ingest_phase

        state = _make_ingest_state(input_path="/nonexistent/workbook.twb")
        with patch(
            "tableau_migrate.agent.phases.read_twb_file",
            return_value={"error": "File not found"},
        ):
            result = run_ingest_phase(state)

        assert "raw_inventory" in result
        assert "error" in result["raw_inventory"]


class TestValidatePhase:
    """Validate phase sets needs_refinement based on validation results."""

    def test_validate_sets_needs_refinement_on_failure(self):
        from tableau_migrate.agent.phases import run_validate_phase

        state: MigrationState = {
            "input_path": "/fake/workbook.twb",
            "output_dir": "/fake/output",
            "mode": "auto",
            "config": {},
            "raw_inventory": {},
            "semantic_model": {},
            "reasoning_log": [],
            "migration_plan": {},
            "generated_artifacts": {"orders.view.lkml": "invalid content {{"},
            "validation_results": [],
            "needs_refinement": False,
            "refinement_feedback": "",
            "refinement_count": 0,
            "pending_human_decisions": [],
            "human_responses": [],
            "messages": [],
        }

        with patch(
            "tableau_migrate.agent.phases.validate_lookml_syntax",
            return_value={"valid": False, "errors": ["Unclosed block"]},
        ):
            result = run_validate_phase(state)

        assert result["needs_refinement"] is True
        assert len(result["validation_results"]) > 0

    def test_validate_clears_needs_refinement_on_success(self):
        from tableau_migrate.agent.phases import run_validate_phase

        state: MigrationState = {
            "input_path": "/fake/workbook.twb",
            "output_dir": "/fake/output",
            "mode": "auto",
            "config": {},
            "raw_inventory": {},
            "semantic_model": {},
            "reasoning_log": [],
            "migration_plan": {},
            "generated_artifacts": {"orders.view.lkml": "view: orders {}"},
            "validation_results": [],
            "needs_refinement": False,
            "refinement_feedback": "",
            "refinement_count": 0,
            "pending_human_decisions": [],
            "human_responses": [],
            "messages": [],
        }

        with patch(
            "tableau_migrate.agent.phases.validate_lookml_syntax",
            return_value={"valid": True, "errors": []},
        ):
            result = run_validate_phase(state)

        assert result["needs_refinement"] is False

    def test_validate_writes_validation_report_md(self, tmp_path):
        from tableau_migrate.agent.phases import run_validate_phase

        state: MigrationState = {
            "input_path": "/fake/workbook.twb",
            "output_dir": str(tmp_path),
            "mode": "auto",
            "config": {},
            "raw_inventory": {},
            "semantic_model": {},
            "reasoning_log": [],
            "migration_plan": {},
            "generated_artifacts": {"orders.view.lkml": "view: orders {}"},
            "validation_results": [],
            "needs_refinement": False,
            "refinement_feedback": "",
            "refinement_count": 0,
            "pending_human_decisions": [],
            "human_responses": [],
            "messages": [],
        }

        with patch(
            "tableau_migrate.agent.phases.validate_lookml_syntax",
            return_value={"valid": True, "errors": []},
        ):
            run_validate_phase(state)

        report = tmp_path / "reports" / "validation_report.md"
        assert report.exists(), "validation_report.md was not written by run_validate_phase"
        assert len(report.read_text()) > 0


class TestValidationFeedbackLoop:
    """Validate → generate loop is bounded to MAX_REFINEMENT_RETRIES."""

    def test_should_refine_when_needs_refinement_and_under_limit(self):
        from tableau_migrate.agent.graph import should_refine

        state = {
            "needs_refinement": True,
            "refinement_count": 0,
        }
        result = should_refine(state)
        assert result == "generate"

    def test_should_not_refine_when_limit_reached(self):
        from tableau_migrate.agent.graph import should_refine

        state = {
            "needs_refinement": True,
            "refinement_count": MAX_REFINEMENT_RETRIES,
        }
        result = should_refine(state)
        assert result == "done"

    def test_should_not_refine_when_no_refinement_needed(self):
        from tableau_migrate.agent.graph import should_refine

        state = {
            "needs_refinement": False,
            "refinement_count": 0,
        }
        result = should_refine(state)
        assert result == "done"

    def test_refinement_count_incremented_on_retry(self):
        from tableau_migrate.agent.phases import run_validate_phase

        state: MigrationState = {
            "input_path": "/fake/workbook.twb",
            "output_dir": "/fake/output",
            "mode": "auto",
            "config": {},
            "raw_inventory": {},
            "semantic_model": {},
            "reasoning_log": [],
            "migration_plan": {},
            "generated_artifacts": {"test.lkml": "invalid"},
            "validation_results": [],
            "needs_refinement": False,
            "refinement_feedback": "",
            "refinement_count": 1,
            "pending_human_decisions": [],
            "human_responses": [],
            "messages": [],
        }

        with patch(
            "tableau_migrate.agent.phases.validate_lookml_syntax",
            return_value={"valid": False, "errors": ["error"]},
        ):
            result = run_validate_phase(state)

        assert result["refinement_count"] == 2
