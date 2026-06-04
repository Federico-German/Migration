"""RED tests for validation framework (tasks 13.1-13.10)."""

import json
import pytest


def _make_complete_output(tmp_path):
    """Populate tmp_path with a minimal complete migration output structure."""
    (tmp_path / "reports").mkdir(parents=True, exist_ok=True)
    (tmp_path / "lookml" / "views").mkdir(parents=True, exist_ok=True)
    (tmp_path / "lookml" / "models").mkdir(parents=True, exist_ok=True)

    for fname in [
        "reports/migration_report.md",
        "reports/decision_log.md",
        "reports/field_mapping.csv",
        "reports/unsupported_features.md",
        "reports/warnings.md",
    ]:
        (tmp_path / fname).write_text("# placeholder\n")

    (tmp_path / "semantic_graph.json").write_text(
        json.dumps({"nodes": [], "edges": []})
    )
    (tmp_path / "inventory.json").write_text(
        json.dumps({"workbook_name": "test"})
    )
    (tmp_path / "normalized_semantic_model.json").write_text(
        json.dumps({"id": "workbook_abc", "datasources": []})
    )
    view_content = (
        "view: sales {\n"
        "  sql_table_name: sales ;;\n"
        "  dimension: category {\n"
        "    label: \"Category\"\n"
        "    type: string\n"
        "    sql: ${TABLE}.category ;;\n"
        "  }\n"
        "}\n"
    )
    (tmp_path / "lookml" / "views" / "sales.view.lkml").write_text(view_content)
    (tmp_path / "lookml" / "models" / "migrated.model.lkml").write_text(
        "connection: \"test\"\n"
    )
    return tmp_path


# ---------------------------------------------------------------------------
# 13.1  Validation run produces reports/validation_report.md
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_validation_produces_report(tmp_path):
    """13.1 Running validation writes reports/validation_report.md."""
    from tableau_migrate.validation.runner import run_validation

    _make_complete_output(tmp_path)
    run_validation(tmp_path)

    report = tmp_path / "reports" / "validation_report.md"
    assert report.exists()
    assert len(report.read_text()) > 0


# ---------------------------------------------------------------------------
# 13.2  Missing required artifact causes validation failure
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_missing_artifact_causes_validation_failure(tmp_path):
    """13.2 A missing required artifact appears in the validation report."""
    from tableau_migrate.validation.runner import run_validation

    _make_complete_output(tmp_path)
    (tmp_path / "inventory.json").unlink()

    result = run_validation(tmp_path)

    assert not result.passed
    assert any("inventory.json" in r.details for r in result.checks)


# ---------------------------------------------------------------------------
# 13.3  Object in normalized model but missing from graph fails validation
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_object_missing_from_graph_fails_validation(tmp_path):
    """13.3 A datasource in the normalized model but absent from graph fails."""
    from tableau_migrate.validation.runner import run_validation

    _make_complete_output(tmp_path)
    (tmp_path / "normalized_semantic_model.json").write_text(
        json.dumps({
            "id": "workbook_abc",
            "datasources": [
                {"id": "datasource_orphan", "name": "orphan", "fields": []}
            ],
        })
    )
    (tmp_path / "semantic_graph.json").write_text(
        json.dumps({"nodes": [], "edges": []})
    )

    result = run_validation(tmp_path)
    assert not result.passed
    assert any("orphan" in r.details or "graph" in r.details.lower()
               for r in result.checks if r.status == "fail")


# ---------------------------------------------------------------------------
# 13.4  Malformed .lkml file fails syntax-sanity check
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_malformed_lkml_fails_syntax_check(tmp_path):
    """13.4 A .lkml file with unmatched braces fails syntax validation."""
    from tableau_migrate.validation.runner import run_validation

    _make_complete_output(tmp_path)
    (tmp_path / "lookml" / "views" / "broken.view.lkml").write_text(
        "view: broken {\n  dimension: x {\n    type: string\n"
        # Missing closing braces
    )

    result = run_validation(tmp_path)
    assert not result.passed
    assert any(
        "broken" in r.details and r.status == "fail"
        for r in result.checks
    )


# ---------------------------------------------------------------------------
# 13.5  Unsupported field in LookML block fails validation
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_unsupported_field_in_lkml_fails_validation(tmp_path):
    """13.5 A known-unsupported field name appearing in LookML fails."""
    from tableau_migrate.validation.runner import run_validation

    _make_complete_output(tmp_path)
    (tmp_path / "lookml" / "views" / "sales.view.lkml").write_text(
        "view: sales {\n"
        "  sql_table_name: sales ;;\n"
        "  measure: running_total_sales {\n"
        "    label: \"Running Total Sales\"\n"
        "    type: sum\n"
        "    sql: ${TABLE}.running_total_sales ;;\n"
        "  }\n"
        "}\n"
    )
    unsupported = [
        {"field_name": "running_total_sales", "view_name": "sales"}
    ]
    result = run_validation(tmp_path, unsupported_field_names=unsupported)

    assert not result.passed
    assert any(
        "running_total_sales" in r.details and r.status == "fail"
        for r in result.checks
    )


# ---------------------------------------------------------------------------
# 13.6  Duplicate normalized identifiers within scope fail validation
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_duplicate_identifiers_fail_validation(tmp_path):
    """13.6 Duplicate LookML identifiers within the same view fail."""
    from tableau_migrate.validation.runner import run_validation

    _make_complete_output(tmp_path)
    (tmp_path / "lookml" / "views" / "sales.view.lkml").write_text(
        "view: sales {\n"
        "  sql_table_name: sales ;;\n"
        "  dimension: category {\n"
        "    label: \"Category\"\n"
        "    type: string\n"
        "    sql: ${TABLE}.category ;;\n"
        "  }\n"
        "  dimension: category {\n"
        "    label: \"Category Duplicate\"\n"
        "    type: string\n"
        "    sql: ${TABLE}.category2 ;;\n"
        "  }\n"
        "}\n"
    )

    result = run_validation(tmp_path)
    assert not result.passed
    assert any(
        "category" in r.details and r.status == "fail"
        for r in result.checks
    )


# ---------------------------------------------------------------------------
# 13.7  Risky items without matching decision-log entry fail validation
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_risky_item_without_decision_log_fails_validation(tmp_path):
    """13.7 Unsupported feature without a decision-log entry fails."""
    from tableau_migrate.validation.runner import run_validation

    _make_complete_output(tmp_path)
    unsupported = [
        {"field_name": "lod_field", "view_name": "sales", "high_risk": True}
    ]
    result = run_validation(
        tmp_path,
        unsupported_field_names=unsupported,
        decision_log_object_ids=set(),
    )

    assert not result.passed
    assert any(r.status == "fail" for r in result.checks)


# ---------------------------------------------------------------------------
# 13.8  LLM-assisted decisions without audit record fail validation
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_llm_decision_without_audit_record_fails_validation(tmp_path):
    """13.8 LLM-assisted decision without matching audit record fails."""
    from tableau_migrate.validation.runner import run_validation

    _make_complete_output(tmp_path)
    result = run_validation(
        tmp_path,
        llm_decision_ids={"decision-xyz"},
        audit_record_decision_ids=set(),
    )

    assert not result.passed
    assert any(r.status == "fail" for r in result.checks)


# ---------------------------------------------------------------------------
# 13.9  Sensitive patterns in output files fail validation
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_sensitive_pattern_in_output_fails_validation(tmp_path):
    """13.9 A sensitive pattern in a report fails validation (no echo)."""
    from tableau_migrate.validation.runner import run_validation

    _make_complete_output(tmp_path)
    (tmp_path / "reports" / "migration_report.md").write_text(
        "# Migration Report\n\npassword=hunter2\n"
    )

    result = run_validation(tmp_path)
    assert not result.passed
    failing = [r for r in result.checks if r.status == "fail"]
    assert any("sensitive" in r.details.lower() or "secret" in r.details.lower()
               for r in failing)
    for r in failing:
        assert "hunter2" not in r.details


# ---------------------------------------------------------------------------
# 13.10  Validation never invokes the OpenAI mock
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_validation_never_calls_openai(
    tmp_path, openai_mock_that_fails, monkeypatch
):
    """13.10 Validation must not call the OpenAI provider."""
    import tableau_migrate.validation.runner as runner_module
    monkeypatch.setattr(
        runner_module, "_llm_provider", openai_mock_that_fails, raising=False
    )

    from tableau_migrate.validation.runner import run_validation

    _make_complete_output(tmp_path)
    result = run_validation(tmp_path)
    assert result is not None
