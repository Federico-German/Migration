"""Tests for dashboard generation in run_generate_phase (tasks 1.1-3.3)."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, ToolCall


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _ai_msg(usage=None):
    msg = AIMessage(content="done")
    msg.tool_calls = []
    msg.usage_metadata = usage or {
        "input_tokens": 10, "output_tokens": 5, "total_tokens": 15,
    }
    return msg


def _ai_msg_with_tool_call(path, content, tool_id="tc1"):
    tc = ToolCall(
        name="write_lookml_file",
        args={"path": path, "content": content},
        id=tool_id,
    )
    msg = AIMessage(content="writing file")
    msg.tool_calls = [tc]
    msg.usage_metadata = {"input_tokens": 20,
                          "output_tokens": 10, "total_tokens": 30}
    return msg


def _mock_llm(responses=None):
    mock = MagicMock()
    if responses:
        mock.invoke.side_effect = responses
    else:
        mock.invoke.return_value = _ai_msg()
    mock.bind_tools.return_value = mock
    return mock


def _make_normalized_model_json(with_dashboards=True):
    from tableau_migrate.semantic.models import (
        NormalizedSemanticLayer,
        NormalizedDashboard,
        NormalizedWorksheet,
        NormalizedDatasource,
    )
    dashboards = []
    worksheets = []
    if with_dashboards:
        dashboards = [
            NormalizedDashboard(
                id="db-1",
                name="sales_overview",
                label="Sales Overview",
                worksheet_names=["Revenue by Region"],
            )
        ]
        worksheets = [
            NormalizedWorksheet(
                id="ws-1",
                name="revenue_by_region",
                label="Revenue by Region",
                datasource_name="sales_data",
                mark_type="Bar",
                used_field_names=[],
            )
        ]
    layer = NormalizedSemanticLayer(
        id="layer-1",
        name="test_workbook",
        label="Test Workbook",
        dashboards=dashboards,
        worksheets=worksheets,
        datasources=[
            NormalizedDatasource(
                id="ds-1",
                name="sales_data",
                label="Sales Data",
                fields=[],
            )
        ],
    )
    return layer.model_dump_json()


def _make_state(output_dir, normalized_model_json="", **overrides):
    base = {
        "input_path": "/fake/workbook.twb",
        "output_dir": output_dir,
        "mode": "auto",
        "config": {"llm": _mock_llm()},
        "raw_inventory": {},
        "normalized_model": normalized_model_json,
        "semantic_model": {"views": []},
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
# 1.1  get_system_prompt("generate_dashboard") returns the dashboard prompt
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_get_system_prompt_generate_dashboard_returns_string():
    """1.1 get_system_prompt('generate_dashboard') must return a non-empty string."""
    from tableau_migrate.agent.prompts import get_system_prompt
    prompt = get_system_prompt("generate_dashboard")
    assert isinstance(prompt, str)
    assert len(prompt) > 50


@pytest.mark.unit
def test_dashboard_enrich_prompt_mentions_write_lookml_file():
    """1.1 Dashboard enrichment prompt must instruct use of write_lookml_file tool."""
    from tableau_migrate.agent.prompts import get_system_prompt
    prompt = get_system_prompt("generate_dashboard")
    assert "write_lookml_file" in prompt


@pytest.mark.unit
def test_get_system_prompt_unknown_phase_still_raises():
    """1.1 Unknown phase still raises ValueError."""
    from tableau_migrate.agent.prompts import get_system_prompt
    import pytest
    with pytest.raises(ValueError):
        get_system_prompt("nonexistent_phase")


# ---------------------------------------------------------------------------
# 2.1  Baseline written to _working/dashboards_baseline/ when dashboards exist
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_baseline_written_when_dashboards_present():
    """2.1 run_generate_phase writes baseline to _working/dashboards_baseline/."""
    from tableau_migrate.agent.phases import run_generate_phase

    with tempfile.TemporaryDirectory() as tmpdir:
        normalized_json = _make_normalized_model_json(with_dashboards=True)
        state = _make_state(tmpdir, normalized_model_json=normalized_json)
        run_generate_phase(state)

        baseline_dir = Path(tmpdir) / "_working" / "dashboards_baseline"
        assert baseline_dir.exists(), "_working/dashboards_baseline/ must be created"
        baseline_files = list(baseline_dir.glob("*.dashboard.lkml"))
        assert len(
            baseline_files) == 1, f"Expected 1 baseline, got {len(baseline_files)}"
        assert baseline_files[0].name == "sales_overview.dashboard.lkml"


@pytest.mark.unit
def test_baseline_content_is_valid_dashboard_lkml():
    """2.1 Baseline content must contain valid dashboard structure."""
    from tableau_migrate.agent.phases import run_generate_phase

    with tempfile.TemporaryDirectory() as tmpdir:
        normalized_json = _make_normalized_model_json(with_dashboards=True)
        state = _make_state(tmpdir, normalized_model_json=normalized_json)
        run_generate_phase(state)

        baseline_file = (
            Path(tmpdir) / "_working" / "dashboards_baseline" /
            "sales_overview.dashboard.lkml"
        )
        content = baseline_file.read_text()
        assert "- dashboard: sales_overview" in content
        assert "title:" in content


# ---------------------------------------------------------------------------
# 2.2  Baseline NOT in generated_artifacts; no baselines when no dashboards
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_baseline_not_in_generated_artifacts():
    """2.2 Baseline files must NOT appear in generated_artifacts."""
    from tableau_migrate.agent.phases import run_generate_phase

    with tempfile.TemporaryDirectory() as tmpdir:
        normalized_json = _make_normalized_model_json(with_dashboards=True)
        state = _make_state(tmpdir, normalized_model_json=normalized_json)
        result = run_generate_phase(state)

        artifacts = result.get("generated_artifacts", {})
        baseline_keys = [k for k in artifacts if "_working" in k]
        assert baseline_keys == [
        ], f"Baseline keys must not be in generated_artifacts: {baseline_keys}"


@pytest.mark.unit
def test_no_baselines_when_no_dashboards():
    """2.2 No _working/ dir created when workbook has no dashboards."""
    from tableau_migrate.agent.phases import run_generate_phase

    with tempfile.TemporaryDirectory() as tmpdir:
        normalized_json = _make_normalized_model_json(with_dashboards=False)
        state = _make_state(tmpdir, normalized_model_json=normalized_json)
        run_generate_phase(state)

        working_dir = Path(tmpdir) / "_working"
        assert not working_dir.exists(), "_working/ must not be created when no dashboards"


@pytest.mark.unit
def test_no_baselines_when_no_normalized_model():
    """2.2 No _working/ dir when normalized_model is empty string."""
    from tableau_migrate.agent.phases import run_generate_phase

    with tempfile.TemporaryDirectory() as tmpdir:
        state = _make_state(tmpdir, normalized_model_json="")
        run_generate_phase(state)

        working_dir = Path(tmpdir) / "_working"
        assert not working_dir.exists()


# ---------------------------------------------------------------------------
# 3.1  Enriched dashboard in generated_artifacts and written to lookml/dashboards/
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_enriched_dashboard_in_generated_artifacts():
    """3.1 After enrichment, .dashboard.lkml must appear in generated_artifacts."""
    from tableau_migrate.agent.phases import run_generate_phase

    with tempfile.TemporaryDirectory() as tmpdir:
        enriched_path = os.path.join(
            tmpdir, "lookml", "dashboards", "sales_overview.dashboard.lkml")
        enriched_content = "- dashboard: sales_overview\n  title: \"Sales Overview\"\n  layout: newspaper\n\n  elements:\n"

        mock_llm = _mock_llm([
            _ai_msg_with_tool_call(enriched_path, enriched_content, "tc_dash"),
            _ai_msg(),
        ])

        normalized_json = _make_normalized_model_json(with_dashboards=True)
        state = _make_state(
            tmpdir,
            normalized_model_json=normalized_json,
            config={"llm": mock_llm},
        )
        result = run_generate_phase(state)

        artifacts = result.get("generated_artifacts", {})
        dashboard_keys = [k for k in artifacts if ".dashboard.lkml" in k]
        assert len(
            dashboard_keys) >= 1, f"No dashboard artifacts found. Keys: {list(artifacts.keys())}"


@pytest.mark.unit
def test_enriched_dashboard_file_written_to_disk():
    """3.1 Enriched dashboard written to lookml/dashboards/."""
    from tableau_migrate.agent.phases import run_generate_phase

    with tempfile.TemporaryDirectory() as tmpdir:
        enriched_path = os.path.join(
            tmpdir, "lookml", "dashboards", "sales_overview.dashboard.lkml")
        enriched_content = "- dashboard: sales_overview\n  title: \"Sales Overview Enriched\"\n"

        mock_llm = _mock_llm([
            _ai_msg_with_tool_call(enriched_path, enriched_content, "tc_dash"),
            _ai_msg(),
        ])

        normalized_json = _make_normalized_model_json(with_dashboards=True)
        state = _make_state(
            tmpdir,
            normalized_model_json=normalized_json,
            config={"llm": mock_llm},
        )
        run_generate_phase(state)

        final_file = Path(enriched_path)
        assert final_file.exists(
        ), f"Enriched dashboard file must exist at {final_file}"
        content = final_file.read_text()
        assert "Sales Overview Enriched" in content


# ---------------------------------------------------------------------------
# 3.2  On LLM failure, baseline used as final output
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_fallback_to_baseline_on_llm_failure():
    """3.2 When LLM fails (no write_lookml_file call), baseline used as final output."""
    from tableau_migrate.agent.phases import run_generate_phase

    with tempfile.TemporaryDirectory() as tmpdir:
        # LLM never calls write_lookml_file → no enriched artifact written
        mock_llm = _mock_llm([_ai_msg()])

        normalized_json = _make_normalized_model_json(with_dashboards=True)
        state = _make_state(
            tmpdir,
            normalized_model_json=normalized_json,
            config={"llm": mock_llm},
        )
        result = run_generate_phase(state)

        artifacts = result.get("generated_artifacts", {})
        dashboard_keys = [k for k in artifacts if ".dashboard.lkml" in k]
        # Fallback: baseline content should appear in artifacts
        assert len(
            dashboard_keys) >= 1, "Fallback: baseline must be in generated_artifacts when LLM writes nothing"
        content = list(artifacts[k] for k in dashboard_keys)[0]
        assert "sales_overview" in content


# ---------------------------------------------------------------------------
# 3.3  ReasoningRecord appended per dashboard enrichment
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_reasoning_record_appended_per_dashboard():
    """3.3 A ReasoningRecord with phase='generate' appended for each dashboard."""
    from tableau_migrate.agent.phases import run_generate_phase

    with tempfile.TemporaryDirectory() as tmpdir:
        normalized_json = _make_normalized_model_json(with_dashboards=True)
        state = _make_state(tmpdir, normalized_model_json=normalized_json)
        result = run_generate_phase(state)

        log = result.get("reasoning_log", [])
        dashboard_records = [
            r for r in log
            if r.get("phase") == "generate" and "dashboard" in r.get("decision", "").lower()
        ]
        assert len(
            dashboard_records) >= 1, "Expected at least one dashboard reasoning record"


# ---------------------------------------------------------------------------
# 4.1  .dashboard.lkml files in generated_artifacts are validated
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_validate_phase_validates_dashboard_artifacts():
    """4.1 run_validate_phase validates .dashboard.lkml files in generated_artifacts."""
    from tableau_migrate.agent.phases import run_validate_phase

    with tempfile.TemporaryDirectory() as tmpdir:
        state = {
            "output_dir": tmpdir,
            "config": {},
            "generated_artifacts": {
                os.path.join(tmpdir, "views", "sales.view.lkml"): "view: sales { sql_table_name: sales ;; }",
                os.path.join(tmpdir, "lookml", "dashboards", "sales_overview.dashboard.lkml"):
                    "- dashboard: sales_overview\n  title: \"Sales Overview\"\n  layout: newspaper\n\n  elements:\n",
            },
            "refinement_count": 0,
        }
        result = run_validate_phase(state)

        validated_files = [r["file"]
                           for r in result.get("validation_results", [])]
        assert any(".dashboard.lkml" in f for f in validated_files), (
            f"Dashboard file not validated. Validated: {validated_files}"
        )


# ---------------------------------------------------------------------------
# 4.2  build_result includes dashboard files in lkml_artifacts
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Dashboard retry-skip: on refinement_count > 0, existing dashboard artifacts
# are preserved and the LLM enrichment loop is NOT re-invoked
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_dashboard_enrichment_skipped_on_retry_when_artifacts_exist():
    """When refinement_count > 0 and dashboard artifacts already exist,
    run_generate_phase must NOT invoke the LLM for dashboard enrichment."""
    from tableau_migrate.agent.phases import run_generate_phase

    with tempfile.TemporaryDirectory() as tmpdir:
        dashboards_dir = Path(tmpdir) / "lookml" / "dashboards"
        dashboards_dir.mkdir(parents=True, exist_ok=True)
        existing_path = str(dashboards_dir / "sales_overview.dashboard.lkml")
        existing_content = "- dashboard: sales_overview\n  title: \"Sales (existing)\"\n"

        mock_llm = _mock_llm([_ai_msg()])

        normalized_json = _make_normalized_model_json(with_dashboards=True)
        state = _make_state(
            tmpdir,
            normalized_model_json=normalized_json,
            config={"llm": mock_llm},
            refinement_count=1,
            generated_artifacts={existing_path: existing_content},
        )
        result = run_generate_phase(state)

        artifacts = result.get("generated_artifacts", {})
        dashboard_keys = [k for k in artifacts if ".dashboard.lkml" in k]
        assert len(
            dashboard_keys) >= 1, "Existing dashboard artifact must be preserved"

        artifact_content = artifacts[existing_path]
        assert artifact_content == existing_content, (
            "Dashboard artifact content must be unchanged on retry"
        )

        dashboard_llm_calls = mock_llm.invoke.call_count
        assert dashboard_llm_calls == 0, (
            f"LLM must not be called for dashboard enrichment on retry, "
            f"but was called {dashboard_llm_calls} time(s)"
        )


@pytest.mark.unit
def test_dashboard_enrichment_runs_normally_on_first_pass():
    """When refinement_count is 0 (first pass), enrichment ReAct loop runs normally."""
    from tableau_migrate.agent.phases import run_generate_phase

    with tempfile.TemporaryDirectory() as tmpdir:
        enriched_path = os.path.join(
            tmpdir, "lookml", "dashboards", "sales_overview.dashboard.lkml")
        enriched_content = "- dashboard: sales_overview\n  title: \"Sales Enriched\"\n"

        mock_llm = _mock_llm([
            _ai_msg_with_tool_call(
                enriched_path, enriched_content, "tc_retry"),
            _ai_msg(),
        ])

        normalized_json = _make_normalized_model_json(with_dashboards=True)
        state = _make_state(
            tmpdir,
            normalized_model_json=normalized_json,
            config={"llm": mock_llm},
            refinement_count=0,
        )
        result = run_generate_phase(state)

        artifacts = result.get("generated_artifacts", {})
        dashboard_keys = [k for k in artifacts if ".dashboard.lkml" in k]
        assert len(
            dashboard_keys) >= 1, "Dashboard must be generated on first pass"


@pytest.mark.unit
def test_build_result_includes_dashboard_in_lkml_artifacts():
    """4.2 build_result maps .dashboard.lkml files into lkml_artifacts."""
    from tableau_migrate.pipeline import build_result

    with tempfile.TemporaryDirectory() as tmpdir:
        output_dir = Path(tmpdir)
        dashboard_abs = str(output_dir / "lookml" /
                            "dashboards" / "sales_overview.dashboard.lkml")
        view_abs = str(output_dir / "views" / "sales.view.lkml")

        final_state = {
            "semantic_model": {"views": []},
            "decision_log": [],
            "unsupported_features": [],
            "raw_inventory": {},
            "normalized_model": "",
            "semantic_graph_json": "",
            "reasoning_log": [],
            "generated_artifacts": {
                view_abs: "view: sales {}",
                dashboard_abs: "- dashboard: sales_overview\n  title: \"Sales\"\n",
            },
        }

        result = build_result(final_state, output_dir)
        artifact_keys = list(result.lkml_artifacts.keys())
        assert any(".dashboard.lkml" in k for k in artifact_keys), (
            f"No dashboard in lkml_artifacts. Keys: {artifact_keys}"
        )
