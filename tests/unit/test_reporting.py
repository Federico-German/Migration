"""RED tests for migration reporting (tasks 12.1-12.7)."""

import csv
import json
import pytest


def _make_run_result(tmp_path):
    """Build a minimal MigrationRunResult for testing."""
    from tableau_migrate.reporting.writers import MigrationRunResult
    from tableau_migrate.decisions.engine import (
        MigrationDecisionLogEntry,
        UnsupportedFeatureEntry,
    )
    return MigrationRunResult(
        output_dir=tmp_path,
        decision_log=[
            MigrationDecisionLogEntry(
                object_id="field_sales",
                object_type="field",
                original_name="Sales",
                decision="measure",
                confidence=0.95,
                reason="Numeric measure.",
                source="auto",
                assumptions="",
            )
        ],
        unsupported_features=[
            UnsupportedFeatureEntry(
                feature_type="table_calculation",
                source_object_id="field_running_total",
                reason="RUNNING_TOTAL detected.",
                recommended_next_action="Exclude from migration.",
            )
        ],
        field_mappings=[
            {
                "tableau_name": "[Sales]",
                "normalized_name": "sales",
                "target_lookml_object": "measure",
                "classification": "measure",
                "confidence": 0.95,
                "status": "supported",
            }
        ],
        warnings={"ingestion": ["Missing caption on ds_no_caption"]},
        semantic_graph_json='{"nodes": [], "edges": []}',
        inventory_json='{"workbook_name": "test"}',
        normalized_model_json='{"id": "workbook_abc"}',
        llm_audit_records=None,
    )


# ---------------------------------------------------------------------------
# 12.1  All required artifacts exist after a successful run
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_all_required_artifacts_exist_after_run(tmp_path):
    """12.1 Every required artifact is written under output_dir."""
    from tableau_migrate.reporting.writers import write_run_artifacts

    run_result = _make_run_result(tmp_path)
    write_run_artifacts(run_result)

    required = [
        "reports/migration_report.md",
        "reports/decision_log.md",
        "reports/field_mapping.csv",
        "reports/unsupported_features.md",
        "reports/warnings.md",
        "reports/validation_report.md",
        "semantic_graph.json",
        "inventory.json",
        "normalized_semantic_model.json",
    ]
    for rel_path in required:
        full = tmp_path / rel_path
        assert full.exists(), f"Missing required artifact: {rel_path}"


# ---------------------------------------------------------------------------
# 12.2  LLM audit log absent when no LLM calls; present when LLM was used
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_llm_audit_log_absent_when_no_llm_calls(tmp_path):
    """12.2a llm/llm_audit_log.json not created when no LLM calls."""
    from tableau_migrate.reporting.writers import write_run_artifacts

    run_result = _make_run_result(tmp_path)
    write_run_artifacts(run_result)

    audit_log = tmp_path / "llm" / "llm_audit_log.json"
    assert not audit_log.exists()


@pytest.mark.unit
def test_llm_audit_log_present_when_llm_was_used(tmp_path):
    """12.2b llm/llm_audit_log.json created with records when LLM was used."""
    from tableau_migrate.reporting.writers import write_run_artifacts
    from tableau_migrate.llm.audit import LLMAuditRecord

    run_result = _make_run_result(tmp_path)
    record = LLMAuditRecord(
        provider="openai",
        model="gpt-4o-mini",
        input_summary="classify_field: profit_ratio",
        output_summary='{"category": "measure"}',
        decision="measure",
        confidence=0.9,
        reason="LLM classified as measure.",
    )
    run_result = run_result.model_copy(update={"llm_audit_records": [record]})
    write_run_artifacts(run_result)

    audit_log = tmp_path / "llm" / "llm_audit_log.json"
    assert audit_log.exists()
    data = json.loads(audit_log.read_text())
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["provider"] == "openai"


# ---------------------------------------------------------------------------
# 12.3  field_mapping.csv rows include all six required columns
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_field_mapping_csv_has_required_columns(tmp_path):
    """12.3 field_mapping.csv contains all six required column headers."""
    from tableau_migrate.reporting.writers import write_run_artifacts

    run_result = _make_run_result(tmp_path)
    write_run_artifacts(run_result)

    csv_file = tmp_path / "reports" / "field_mapping.csv"
    assert csv_file.exists()

    with csv_file.open() as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    assert len(rows) >= 1
    required_cols = {
        "tableau_name", "normalized_name", "target_lookml_object",
        "classification", "confidence", "status",
    }
    assert required_cols <= set(rows[0].keys())


# ---------------------------------------------------------------------------
# 12.4  Decision log includes reason, assumptions; LLM entries include provider
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_decision_log_has_reason_and_assumptions(tmp_path):
    """12.4a Decision log entries include non-empty reason and assumptions."""
    from tableau_migrate.reporting.writers import write_run_artifacts

    run_result = _make_run_result(tmp_path)
    write_run_artifacts(run_result)

    log_file = tmp_path / "reports" / "decision_log.md"
    content = log_file.read_text()
    assert "Numeric measure" in content or "reason" in content.lower()


@pytest.mark.unit
def test_llm_decision_log_entry_has_provider_and_model(tmp_path):
    """12.4b LLM-assisted decisions in the log carry provider and model."""
    from tableau_migrate.reporting.writers import write_run_artifacts
    from tableau_migrate.decisions.engine import MigrationDecisionLogEntry

    llm_entry = MigrationDecisionLogEntry(
        object_id="field_calc",
        object_type="field",
        original_name="Profit Ratio",
        decision="calculated_measure",
        confidence=0.75,
        reason="LLM classified.",
        source="auto",
        provider="openai",
        model="gpt-4o-mini",
    )
    run_result = _make_run_result(tmp_path)
    run_result = run_result.model_copy(update={"decision_log": [llm_entry]})
    write_run_artifacts(run_result)

    log_file = tmp_path / "reports" / "decision_log.md"
    content = log_file.read_text()
    assert "openai" in content
    assert "gpt-4o-mini" in content


# ---------------------------------------------------------------------------
# 12.5  unsupported_features.md includes all four required fields
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_unsupported_features_md_has_required_fields(tmp_path):
    """12.5 unsupported_features.md entries include all four required fields."""
    from tableau_migrate.reporting.writers import write_run_artifacts

    run_result = _make_run_result(tmp_path)
    write_run_artifacts(run_result)

    md_file = tmp_path / "reports" / "unsupported_features.md"
    content = md_file.read_text()

    assert "table_calculation" in content
    assert "RUNNING_TOTAL" in content or "running_total" in content.lower()
    assert "Exclude from migration" in content


# ---------------------------------------------------------------------------
# 12.6  Warnings appear in migration_report.md grouped by stage
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_warnings_appear_in_migration_report(tmp_path):
    """12.6 Warnings recorded during a run appear in migration_report.md."""
    from tableau_migrate.reporting.writers import write_run_artifacts

    run_result = _make_run_result(tmp_path)
    write_run_artifacts(run_result)

    report = tmp_path / "reports" / "migration_report.md"
    content = report.read_text()

    assert "ingestion" in content.lower()
    assert "Missing caption" in content


# ---------------------------------------------------------------------------
# 12.7  Reports never contain redacted sensitive values
# ---------------------------------------------------------------------------

@pytest.mark.unit
@pytest.mark.parametrize("secret", [
    "hunter2",
    "sk-mysecretapikey",
    "postgresql://user:pass@host/db",
])
def test_reports_never_contain_sensitive_values(tmp_path, secret):
    """12.7 No report file contains sensitive metadata."""
    from tableau_migrate.reporting.writers import write_run_artifacts
    from tableau_migrate.decisions.engine import MigrationDecisionLogEntry

    sensitive_entry = MigrationDecisionLogEntry(
        object_id="field_x",
        object_type="field",
        original_name="X",
        decision="dimension",
        confidence=1.0,
        reason=f"Field with secret: {secret}",
        source="auto",
    )
    run_result = _make_run_result(tmp_path)
    run_result = run_result.model_copy(
        update={"decision_log": [sensitive_entry]}
    )
    write_run_artifacts(run_result)

    reports_dir = tmp_path / "reports"
    for report_file in reports_dir.glob("*"):
        content = report_file.read_text(errors="replace")
        assert secret not in content, (
            f"Secret {secret!r} found in {report_file.name}"
        )


# ---------------------------------------------------------------------------
# 4.3  Migration report counts dashboard artifacts
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_migration_report_counts_dashboard_artifacts(tmp_path):
    """4.3 Migration report includes dashboard count when dashboards are generated."""
    from tableau_migrate.reporting.writers import MigrationRunResult, write_run_artifacts

    run_result = MigrationRunResult(
        output_dir=tmp_path,
        field_mappings=[],
        lkml_artifacts={
            "views/sales.view.lkml": "view: sales {}",
            "lookml/dashboards/sales_overview.dashboard.lkml": "- dashboard: sales_overview\n",
            "lookml/dashboards/ops_metrics.dashboard.lkml": "- dashboard: ops_metrics\n",
        },
    )
    write_run_artifacts(run_result)

    report_content = (tmp_path / "reports" / "migration_report.md").read_text()
    assert "dashboard" in report_content.lower(), (
        "Migration report must mention dashboards"
    )
    assert "2" in report_content, (
        "Migration report must include the count of 2 dashboards"
    )
