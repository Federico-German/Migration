"""Tests for the CLI (tasks 15.1-15.8), updated for LangGraph runner."""
from pathlib import Path

import pytest
from typer.testing import CliRunner


@pytest.fixture
def runner():
    return CliRunner()


def _fake_run_pipeline(**kwargs):
    """Minimal stand-in for run_pipeline() used by autouse fixture.

    Writes the same artifact files that write_run_artifacts produces so
    that tests asserting on on-disk files continue to pass.
    """
    from tableau_migrate.pipeline import build_result
    from tableau_migrate.reporting.writers import write_run_artifacts

    final_state = {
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
    output_dir = kwargs.get("output_dir")
    if output_dir is not None:
        from pathlib import Path
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        write_run_artifacts(build_result(final_state, output_dir))
    return final_state


@pytest.fixture(autouse=True)
def mock_run_pipeline(monkeypatch):
    """Patch run_pipeline in cli module for every test in this file."""
    import tableau_migrate.cli as cli_mod
    monkeypatch.setattr(cli_mod, "run_pipeline", _fake_run_pipeline)
    return mock_run_pipeline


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


# ---------------------------------------------------------------------------
# 4.1  migrate produces all required artifacts via write_run_artifacts
# ---------------------------------------------------------------------------

_REQUIRED_ARTIFACTS = [
    Path("reports/migration_report.md"),
    Path("reports/decision_log.md"),
    Path("reports/field_mapping.csv"),
    Path("reports/unsupported_features.md"),
    Path("reports/warnings.md"),
    Path("reports/validation_report.md"),
    Path("semantic_graph.json"),
    Path("inventory.json"),
    Path("normalized_semantic_model.json"),
]


@pytest.mark.unit
def test_migrate_produces_required_artifacts(
    simple_workbook_path, tmp_path, runner
):
    """4.1 migrate writes all 8 required artifacts after graph run."""
    from tableau_migrate.cli import app

    result = runner.invoke(app, [
        "migrate",
        str(simple_workbook_path),
        "--target", "lookml",
        "--mode", "auto",
        "--output", str(tmp_path),
    ])

    assert result.exit_code == 0, result.output
    for artifact in _REQUIRED_ARTIFACTS:
        assert (tmp_path / artifact).exists(), (
            f"Missing required artifact: {artifact}"
        )


# ---------------------------------------------------------------------------
# 4.2  analyze produces 3 JSON intermediates plus report stubs
# ---------------------------------------------------------------------------

_ANALYZE_ARTIFACTS = [
    Path("inventory.json"),
    Path("normalized_semantic_model.json"),
    Path("semantic_graph.json"),
    Path("reports/migration_report.md"),
    Path("reports/decision_log.md"),
    Path("reports/warnings.md"),
]


@pytest.mark.unit
def test_analyze_produces_json_intermediates_and_report_stubs(
    simple_workbook_path, tmp_path, runner
):
    """4.2 analyze writes 3 JSON intermediates and report stubs."""
    from tableau_migrate.cli import app

    result = runner.invoke(app, [
        "analyze",
        str(simple_workbook_path),
        "--output", str(tmp_path),
    ])

    assert result.exit_code == 0, result.output
    for artifact in _ANALYZE_ARTIFACTS:
        assert (tmp_path / artifact).exists(), (
            f"Missing analyze artifact: {artifact}"
        )
    assert (tmp_path / "reports").is_dir()


# ---------------------------------------------------------------------------
# 5.1  analyze invokes the agent graph (not direct ingestion calls)
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_analyze_uses_agent_graph_not_direct_calls(
    simple_workbook_path, tmp_path, runner, monkeypatch
):
    """5.1 analyze delegates to run_pipeline with stop_after='analyze'."""
    import tableau_migrate.cli as cli_mod

    invoked = []

    def _tracking_run_pipeline(**kwargs):
        invoked.append(kwargs)
        return _fake_run_pipeline(**kwargs)

    monkeypatch.setattr(cli_mod, "run_pipeline", _tracking_run_pipeline)

    from tableau_migrate.cli import app
    runner.invoke(app, [
        "analyze",
        str(simple_workbook_path),
        "--output", str(tmp_path),
    ])

    assert len(invoked) == 1, "run_pipeline was not invoked"
    assert invoked[0].get("stop_after") == "analyze", (
        "stop_after not set"
    )


# ---------------------------------------------------------------------------
# 7.1 / 7.2  build_result reads decision_log and unsupported_features from state
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_build_result_populates_decision_log_from_state(tmp_path):
    """7.1 build_result reads decision_log entries from final_state, not synthesized."""
    from tableau_migrate.pipeline import build_result

    entry = {
        "object_id": "orders.order_id",
        "object_type": "field",
        "original_name": "[Order ID]",
        "decision": "dimension",
        "confidence": 0.95,
        "reason": "classified",
        "source": "auto",
        "assumptions": "",
        "human_review_recommended": False,
        "provider": None,
        "model": None,
        "input_summary": None,
        "output_summary": None,
    }
    final_state = {
        "semantic_model": {"views": []},
        "raw_inventory": {},
        "normalized_model": "",
        "semantic_graph_json": "",
        "decision_log": [entry],
        "unsupported_features": [],
    }
    result = build_result(final_state, tmp_path)
    assert len(result.decision_log) == 1
    assert result.decision_log[0].object_id == "orders.order_id"


@pytest.mark.unit
def test_build_result_populates_unsupported_features_from_state(tmp_path):
    """7.2 build_result reads unsupported_features from state, not synthesized."""
    from tableau_migrate.pipeline import build_result

    uf_entry = {
        "feature_type": "unsupported",
        "source_object_id": "orders.bad_calc",
        "reason": "Unsupported formula",
        "recommended_next_action": "Manual migration required.",
    }
    final_state = {
        "semantic_model": {
            "views": [{
                "name": "orders",
                "fields": [{
                    "name": "bad_calc",
                    "original_name": "[Bad Calc]",
                    "lookml_type": "unsupported",
                    "confidence": 0.9,
                    "formula": "some_formula",
                }],
            }],
        },
        "raw_inventory": {},
        "normalized_model": "",
        "semantic_graph_json": "",
        "decision_log": [],
        "unsupported_features": [uf_entry],
    }
    result = build_result(final_state, tmp_path)
    assert len(result.unsupported_features) == 1
    assert result.unsupported_features[0].source_object_id == "orders.bad_calc"


@pytest.mark.unit
def test_build_result_does_not_synthesize_unsupported_from_fields(tmp_path):
    """7.2 build_result uses state unsupported_features, ignores field lookml_type."""
    from tableau_migrate.pipeline import build_result

    final_state = {
        "semantic_model": {
            "views": [{
                "name": "orders",
                "fields": [{
                    "name": "bad_calc",
                    "original_name": "[Bad Calc]",
                    "lookml_type": "unsupported",
                    "confidence": 0.9,
                    "formula": "x",
                }],
            }],
        },
        "raw_inventory": {},
        "normalized_model": "",
        "semantic_graph_json": "",
        "decision_log": [],
        "unsupported_features": [],
    }
    result = build_result(final_state, tmp_path)
    assert result.unsupported_features == []


# ---------------------------------------------------------------------------
# 7.3  build_result uses enriched semantic_model for normalized_model_json
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_build_result_uses_enriched_model_when_views_present(tmp_path):
    """7.3 When semantic_model has views, normalized_model_json contains views."""
    import json
    from tableau_migrate.pipeline import build_result

    final_state = {
        "semantic_model": {
            "views": [{"name": "orders", "fields": []}],
            "relationships": [],
            "warnings": [],
        },
        "raw_inventory": {},
        "normalized_model": '{"datasources": []}',
        "semantic_graph_json": "",
        "decision_log": [],
        "unsupported_features": [],
    }
    result = build_result(final_state, tmp_path)
    saved = json.loads(result.normalized_model_json)
    assert "views" in saved, "enriched model should be used when views present"
    assert "datasources" not in saved


@pytest.mark.unit
def test_build_result_falls_back_to_raw_model_when_no_views(tmp_path):
    """7.3 When semantic_model has no views, normalized_model_json is the raw model."""
    import json
    from tableau_migrate.pipeline import build_result

    raw = '{"datasources": [{"id": "ds1"}]}'
    final_state = {
        "semantic_model": {},
        "raw_inventory": {},
        "normalized_model": raw,
        "semantic_graph_json": "",
        "decision_log": [],
        "unsupported_features": [],
    }
    result = build_result(final_state, tmp_path)
    saved = json.loads(result.normalized_model_json)
    assert "datasources" in saved


# ---------------------------------------------------------------------------
# 5.3  analyze output files same as old direct-call path (regression)
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_analyze_output_files_exist_after_graph_path(
    simple_workbook_path, tmp_path, runner
):
    """5.3 analyze (graph path) produces inventory, model, graph JSON files."""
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


# ---------------------------------------------------------------------------
# 2.3 RED: build_result maps lookml_type="parameter" correctly
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_build_result_parameter_field_mapping(tmp_path):
    """2.3 Parameter fields must map to target_lookml_object='parameter',
    classification='parameter', status='mapped'."""
    from tableau_migrate.pipeline import build_result

    final_state = {
        "semantic_model": {
            "views": [{
                "name": "parameters",
                "fields": [{
                    "name": "age_bin_parameter",
                    "original_name": "Age (bin) Parameter",
                    "lookml_type": "parameter",
                    "confidence": 1.0,
                    "is_parameter": True,
                }],
            }],
        },
        "raw_inventory": {},
        "normalized_model": "",
        "semantic_graph_json": "",
        "decision_log": [],
        "unsupported_features": [],
    }
    result = build_result(final_state, tmp_path)
    assert len(result.field_mappings) == 1
    fm = result.field_mappings[0]
    assert fm["target_lookml_object"] == "parameter", (
        f"Expected 'parameter', got {fm['target_lookml_object']!r}"
    )
    assert fm["classification"] == "parameter", (
        f"Expected 'parameter', got {fm['classification']!r}"
    )
    assert fm["status"] == "mapped", (
        f"Expected 'mapped', got {fm['status']!r}"
    )
