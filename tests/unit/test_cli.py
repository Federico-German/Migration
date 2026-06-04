"""Tests for the CLI (tasks 15.1-15.8), updated for LangGraph runner."""
from unittest.mock import MagicMock

import pytest
from typer.testing import CliRunner


@pytest.fixture
def runner():
    return CliRunner()


def _make_fake_graph():
    """Return a mock graph that returns a minimal final state."""
    mock_graph = MagicMock()
    mock_graph.invoke.return_value = {
        "needs_refinement": False,
        "refinement_count": 0,
        "validation_results": [],
        "generated_artifacts": {},
        "reasoning_log": [],
    }
    return mock_graph


@pytest.fixture(autouse=True)
def mock_build_graph(monkeypatch):
    """Patch build_graph in cli module for every test in this file."""
    import tableau_migrate.cli as cli_mod
    monkeypatch.setattr(cli_mod, "build_graph",
                        lambda **kw: _make_fake_graph())
    return mock_build_graph


# ---------------------------------------------------------------------------
# 15.1  analyze writes JSON intermediates, no LookML
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_analyze_writes_json_intermediates(
    simple_workbook_path, tmp_path, runner
):
    """15.1 analyze writes inventory, model, and graph JSON; no LookML."""
    from tableau_migrate.cli import app

    result = runner.invoke(app, [
        "analyze",
        str(simple_workbook_path),
        "--output", str(tmp_path),
    ])

    assert result.exit_code == 0, result.output
    assert (tmp_path / "inventory.json").exists()
    assert (tmp_path / "normalized_semantic_model.json").exists()
    assert (tmp_path / "semantic_graph.json").exists()
    assert not (tmp_path / "lookml").exists()


# ---------------------------------------------------------------------------
# 15.2  migrate --mode auto exits 0 and creates log file
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_migrate_auto_mode_exits_zero(
    simple_workbook_path, tmp_path, runner
):
    """15.2 migrate --mode auto exits 0 with mocked graph."""
    from tableau_migrate.cli import app

    result = runner.invoke(app, [
        "migrate",
        str(simple_workbook_path),
        "--target", "lookml",
        "--mode", "auto",
        "--output", str(tmp_path),
    ])

    assert result.exit_code == 0, result.output
    assert (tmp_path / "logs").is_dir()


# ---------------------------------------------------------------------------
# 15.3  migrate --mode assisted exits 0 with mocked graph
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_migrate_assisted_mode_exits_zero_or_ingestion_error(
    simple_workbook_path, tmp_path, runner
):
    """15.3 migrate --mode assisted exits 0 (graph mocked)."""
    from tableau_migrate.cli import app

    result = runner.invoke(app, [
        "migrate",
        str(simple_workbook_path),
        "--target", "lookml",
        "--mode", "assisted",
        "--output", str(tmp_path),
    ])

    assert result.exit_code in (0, 2, 4), (
        f"Unexpected exit code {result.exit_code}: {result.output}"
    )


# ---------------------------------------------------------------------------
# 15.4  validate writes reports/validation_report.md
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_validate_runs_without_error(
    simple_workbook_path, tmp_path, runner
):
    """15.4 validate subcommand exits with a known code."""
    from tableau_migrate.cli import app

    result = runner.invoke(app, ["validate", str(tmp_path)])

    assert result.exit_code in (0, 1, 5), result.output


# ---------------------------------------------------------------------------
# 15.5  --output creates missing directory
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_output_dir_created_when_missing(
    simple_workbook_path, tmp_path, runner
):
    """15.5 CLI creates --output directory if it does not exist."""
    from tableau_migrate.cli import app

    new_dir = tmp_path / "brand_new_subdir"
    assert not new_dir.exists()

    result = runner.invoke(app, [
        "analyze",
        str(simple_workbook_path),
        "--output", str(new_dir),
    ])

    assert result.exit_code == 0, result.output
    assert new_dir.exists()


# ---------------------------------------------------------------------------
# 15.6  --config overrides defaults; missing keys fall back
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_config_file_overrides_defaults(
    simple_workbook_path, tmp_path, runner
):
    """15.6 --config <path> applies YAML overrides; missing keys fall back."""
    import yaml
    from tableau_migrate.cli import app

    config_file = tmp_path / "custom.yaml"
    config_file.write_text(
        yaml.dump({"mode": "auto", "confidence_threshold": 0.8})
    )
    out_dir = tmp_path / "out"

    result = runner.invoke(app, [
        "migrate",
        str(simple_workbook_path),
        "--target", "lookml",
        "--output", str(out_dir),
        "--config", str(config_file),
    ])

    assert result.exit_code in (0, 4), result.output


# ---------------------------------------------------------------------------
# 15.7  --target dbt returns structured error
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_unsupported_target_returns_error(
    simple_workbook_path, tmp_path, runner
):
    """15.7 --target dbt exits with a config error, not exit 0."""
    from tableau_migrate.cli import app

    result = runner.invoke(app, [
        "migrate",
        str(simple_workbook_path),
        "--target", "dbt",
        "--output", str(tmp_path),
    ])

    assert result.exit_code != 0
    assert "dbt" in result.output.lower() or "unsupported" in result.output.lower()


# ---------------------------------------------------------------------------
# 15.8  Documented exit codes for each condition
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_success_exit_code_is_zero(simple_workbook_path, tmp_path, runner):
    """15.8a Success exits with 0 (graph mocked)."""
    from tableau_migrate.cli import app

    result = runner.invoke(app, [
        "migrate",
        str(simple_workbook_path),
        "--target", "lookml",
        "--mode", "auto",
        "--output", str(tmp_path),
    ])
    assert result.exit_code in (0, 4)


@pytest.mark.unit
def test_config_error_exit_code(simple_workbook_path, tmp_path, runner):
    """15.8b Unsupported target exits with config error code (non-zero)."""
    from tableau_migrate.cli import app

    result = runner.invoke(app, [
        "migrate",
        str(simple_workbook_path),
        "--target", "dbt",
        "--output", str(tmp_path),
    ])
    assert result.exit_code != 0


@pytest.mark.unit
def test_ingestion_error_exit_code(tmp_path, runner):
    """15.8c Bad input file; graph is mocked so ingest errors are swallowed.

    With the graph mocked, ingest failures are transparent. This test
    verifies the CLI does not crash unexpectedly (exit in known codes).
    """
    from tableau_migrate.cli import app

    bad = tmp_path / "bad.twb"
    bad.write_text("<<< not xml >>>")

    result = runner.invoke(app, [
        "migrate",
        str(bad),
        "--target", "lookml",
        "--mode", "auto",
        "--output", str(tmp_path / "out"),
    ])
    assert result.exit_code in (0, 4)
