"""Tests for CLI delegation to run_pipeline() — tasks 3.1-3.5 (RED phase)."""
from __future__ import annotations

import logging
from pathlib import Path
from unittest.mock import patch

import pytest
from typer.testing import CliRunner


@pytest.fixture
def runner():
    return CliRunner()


def _fake_run_pipeline(**kwargs):
    return {
        "needs_refinement": False,
        "refinement_count": 0,
        "validation_results": [],
        "generated_artifacts": {},
        "reasoning_log": [],
        "raw_inventory": {},
        "normalized_model": "",
        "semantic_graph_json": "",
        "semantic_model": {},
        "decision_log": [],
        "unsupported_features": [],
    }


# ---------------------------------------------------------------------------
# 3.1  migrate calls run_pipeline with correct args
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_migrate_delegates_to_run_pipeline(simple_workbook_path, tmp_path, runner):
    """3.1 migrate calls run_pipeline(input_path, output_dir, mode)."""
    with patch(
        "tableau_migrate.cli.run_pipeline",
        side_effect=_fake_run_pipeline,
    ) as mock_rp:
        from tableau_migrate.cli import app
        result = runner.invoke(app, [
            "migrate",
            str(simple_workbook_path),
            "--output", str(tmp_path),
            "--mode", "auto",
        ])

    assert result.exit_code == 0, result.output
    mock_rp.assert_called_once()
    call_kwargs = mock_rp.call_args
    assert call_kwargs.kwargs.get("input_path") == simple_workbook_path or \
        call_kwargs.args[0] == simple_workbook_path or \
        Path(str(call_kwargs.kwargs.get("input_path", ""))) == simple_workbook_path
    assert call_kwargs.kwargs.get("mode") == "auto" or \
        "auto" in str(call_kwargs)


# ---------------------------------------------------------------------------
# 3.2  analyze calls run_pipeline with stop_after="analyze"
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_analyze_delegates_with_stop_after(simple_workbook_path, tmp_path, runner):
    """3.2 analyze passes stop_after='analyze' to run_pipeline."""
    with patch(
        "tableau_migrate.cli.run_pipeline",
        side_effect=_fake_run_pipeline,
    ) as mock_rp:
        from tableau_migrate.cli import app
        result = runner.invoke(app, [
            "analyze",
            str(simple_workbook_path),
            "--output", str(tmp_path),
        ])

    assert result.exit_code == 0, result.output
    mock_rp.assert_called_once()
    call_kwargs = mock_rp.call_args
    assert call_kwargs.kwargs.get("stop_after") == "analyze", (
        f"Expected stop_after='analyze', got: {call_kwargs}"
    )


# ---------------------------------------------------------------------------
# 3.3  migrate accepts a directory as input_path
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_migrate_accepts_directory_input(tmp_path, runner):
    """3.3 migrate can receive a directory path as input_path."""
    input_dir = tmp_path / "inputs"
    input_dir.mkdir()
    output_dir = tmp_path / "out"

    with patch(
        "tableau_migrate.cli.run_pipeline",
        side_effect=_fake_run_pipeline,
    ) as mock_rp:
        from tableau_migrate.cli import app
        result = runner.invoke(app, [
            "migrate",
            str(input_dir),
            "--output", str(output_dir),
        ])

    assert result.exit_code == 0, result.output
    mock_rp.assert_called_once()


# ---------------------------------------------------------------------------
# 3.4  migrate --debug sets logging.DEBUG before run_pipeline is called
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_migrate_debug_flag_sets_logging_before_pipeline(
    simple_workbook_path, tmp_path, runner
):
    """3.4 --debug configures tableau_migrate.agent logger to DEBUG
    before run_pipeline() is invoked."""
    level_at_call_time = []

    def _capture_level(**kwargs):
        level_at_call_time.append(
            logging.getLogger("tableau_migrate.agent").level
        )
        return _fake_run_pipeline(**kwargs)

    with patch("tableau_migrate.cli.run_pipeline", side_effect=_capture_level):
        from tableau_migrate.cli import app
        runner.invoke(app, [
            "migrate",
            str(simple_workbook_path),
            "--output", str(tmp_path),
            "--debug",
        ])

    assert level_at_call_time, "run_pipeline was not called"
    assert level_at_call_time[0] == logging.DEBUG, (
        f"Expected DEBUG ({logging.DEBUG}) level at call time, "
        f"got {level_at_call_time[0]}"
    )


# ---------------------------------------------------------------------------
# 3.5  analyze --debug sets logging.DEBUG before run_pipeline is called
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_analyze_debug_flag_sets_logging_before_pipeline(
    simple_workbook_path, tmp_path, runner
):
    """3.5 analyze --debug configures tableau_migrate.agent logger to DEBUG
    before run_pipeline() is invoked."""
    level_at_call_time = []

    def _capture_level(**kwargs):
        level_at_call_time.append(
            logging.getLogger("tableau_migrate.agent").level
        )
        return _fake_run_pipeline(**kwargs)

    with patch("tableau_migrate.cli.run_pipeline", side_effect=_capture_level):
        from tableau_migrate.cli import app
        runner.invoke(app, [
            "analyze",
            str(simple_workbook_path),
            "--output", str(tmp_path),
            "--debug",
        ])

    assert level_at_call_time, "run_pipeline was not called"
    assert level_at_call_time[0] == logging.DEBUG, (
        f"Expected DEBUG ({logging.DEBUG}) level at call time, "
        f"got {level_at_call_time[0]}"
    )
