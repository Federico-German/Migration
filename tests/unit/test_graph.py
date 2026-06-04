"""Tests for the LangGraph StateGraph core agent (Task 11)."""
from unittest.mock import patch

from tableau_migrate.agent.graph import build_graph, MAX_REFINEMENT_RETRIES
from tableau_migrate.agent.state import MigrationState


class TestGraphConstruction:
    """Graph has four phase nodes with correct edges."""

    def test_graph_has_four_nodes(self):
        graph = build_graph()
        node_names = set(graph.nodes)
        assert "ingest" in node_names
        assert "analyze" in node_names
        assert "generate" in node_names
        assert "validate" in node_names

    def test_graph_compiles_without_error(self):
        graph = build_graph()
        assert graph is not None

    def test_max_refinement_retries_is_bounded(self):
        assert MAX_REFINEMENT_RETRIES >= 1
        assert MAX_REFINEMENT_RETRIES <= 5


class TestIngestPhase:
    """Ingest phase calls read_twb_file and populates raw_inventory."""

    def test_ingest_populates_raw_inventory(self):
        from tableau_migrate.agent.phases import run_ingest_phase

        state: MigrationState = {
            "input_path": "/fake/workbook.twb",
            "output_dir": "/fake/output",
            "mode": "auto",
            "config": {},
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

        with patch(
            "tableau_migrate.agent.phases.read_twb_file",
            return_value={"datasources": [], "worksheets": [], "warnings": []},
        ):
            result = run_ingest_phase(state)

        assert "raw_inventory" in result
        assert "datasources" in result["raw_inventory"]

    def test_ingest_error_stored_in_inventory(self):
        from tableau_migrate.agent.phases import run_ingest_phase

        state: MigrationState = {
            "input_path": "/nonexistent/workbook.twb",
            "output_dir": "/fake/output",
            "mode": "auto",
            "config": {},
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
