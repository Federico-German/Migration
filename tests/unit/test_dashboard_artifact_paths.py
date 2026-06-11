"""Regression tests for dashboard artifact path duplication (fix-dashboard-duplication)."""
from __future__ import annotations

import tempfile
from collections import Counter
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from langchain_core.messages import AIMessage


# ---------------------------------------------------------------------------
# Helpers (mirrors test_dashboard_generate_phase.py)
# ---------------------------------------------------------------------------

def _ai_msg():
    msg = AIMessage(content="done")
    msg.tool_calls = []
    msg.usage_metadata = {"input_tokens": 10,
                          "output_tokens": 5, "total_tokens": 15}
    return msg


def _mock_llm():
    mock = MagicMock()
    mock.invoke.return_value = _ai_msg()
    mock.bind_tools.return_value = mock
    return mock


def _make_normalized_model_json():
    from tableau_migrate.semantic.models import (
        NormalizedDashboard,
        NormalizedDatasource,
        NormalizedSemanticLayer,
        NormalizedWorksheet,
    )
    layer = NormalizedSemanticLayer(
        id="layer-1",
        name="test_workbook",
        label="Test Workbook",
        dashboards=[
            NormalizedDashboard(
                id="db-1", name="overview", label="Overview",
                worksheet_names=["Revenue"],
            ),
        ],
        worksheets=[
            NormalizedWorksheet(
                id="ws-1", name="revenue", label="Revenue",
                datasource_name="sales", mark_type="Bar",
                used_field_names=[],
            ),
        ],
        datasources=[
            NormalizedDatasource(id="ds-1", name="sales",
                                 label="Sales", fields=[]),
        ],
    )
    return layer.model_dump_json()


@pytest.mark.unit
def test_extract_lkml_artifacts_no_duplicate_dashboard_keys():
    """Dashboard artifact keys from _extract_lkml_artifacts must not start with 'lookml/'.

    write_run_artifacts prepends 'lookml/' — if the key already contains
    it, the file ends up at lookml/lookml/dashboards/… (duplicate).
    """
    from tableau_migrate.agent.phases import run_generate_phase
    from tableau_migrate.pipeline import _extract_lkml_artifacts

    with tempfile.TemporaryDirectory() as tmpdir:
        state = {
            "input_path": "/fake/workbook.twb",
            "output_dir": tmpdir,
            "mode": "auto",
            "config": {"llm": _mock_llm()},
            "raw_inventory": {},
            "normalized_model": _make_normalized_model_json(),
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
        result = run_generate_phase(state)
        artifacts = result["generated_artifacts"]
        extracted = _extract_lkml_artifacts(artifacts, Path(tmpdir))

        for key in extracted:
            assert not key.startswith("lookml/"), (
                f"Key {key!r} starts with 'lookml/' — will cause double-nesting "
                "when write_run_artifacts prepends 'lookml/'"
            )


@pytest.mark.unit
def test_write_run_artifacts_no_duplicate_dashboard_files(tmp_path):
    """rglob under lookml/ must return each dashboard basename once; no lookml/lookml/ nesting."""
    from tableau_migrate.reporting.writers import MigrationRunResult, write_run_artifacts

    run_result = MigrationRunResult(
        output_dir=tmp_path,
        field_mappings=[],
        lkml_artifacts={
            "my_view.view.lkml": "view: my_view {}",
            "dashboards/overview.dashboard.lkml": "- dashboard: overview\n",
            "dashboards/detail.dashboard.lkml": "- dashboard: detail\n",
        },
    )
    write_run_artifacts(run_result)

    lookml_root = tmp_path / "lookml"
    all_lkml = list(lookml_root.rglob("*.lkml"))

    basenames = [f.name for f in all_lkml]
    counts = Counter(basenames)
    duplicates = {name: cnt for name, cnt in counts.items() if cnt > 1}
    assert not duplicates, f"Duplicate files under lookml/: {duplicates}"

    nested = tmp_path / "lookml" / "lookml"
    assert not nested.exists(), (
        "lookml/lookml/ directory must not exist — indicates double-nesting bug"
    )
