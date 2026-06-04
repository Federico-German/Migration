"""Validation runner: aggregates check results and writes the report."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from pydantic import BaseModel

from tableau_migrate.validation.checks import (
    ValidationResult,
    check_required_artifacts,
    check_graph_completeness,
    check_lkml_syntax,
    check_no_unsupported_in_lkml,
    check_no_duplicate_identifiers,
    check_risky_items_have_decisions,
    check_llm_decisions_have_audit_records,
    check_no_sensitive_in_reports,
    check_no_aggregates_in_dimensions,
)

# Sentinel patched in tests to detect accidental LLM calls
_llm_provider = None


class ValidationReport(BaseModel):
    """Aggregated result of all validation checks."""

    passed: bool
    checks: List[ValidationResult] = []

    model_config = {"frozen": True}


def run_validation(
    output_dir: Path,
    unsupported_field_names: Optional[List[Dict[str, Any]]] = None,
    decision_log_object_ids: Optional[Set[str]] = None,
    llm_decision_ids: Optional[Set[str]] = None,
    audit_record_decision_ids: Optional[Set[str]] = None,
) -> ValidationReport:
    """Run all validation checks against ``output_dir``.

    Args:
        output_dir: Root directory of the migration run output.
        unsupported_field_names: List of ``{field_name, view_name, high_risk}``
            dicts for unsupported-field checks.
        decision_log_object_ids: Set of object IDs that have decision-log entries.
        llm_decision_ids: Set of decision IDs that were LLM-assisted.
        audit_record_decision_ids: Set of decision IDs that have audit records.

    Returns:
        A ValidationReport with all check results and an overall pass/fail.
    """
    all_results: List[ValidationResult] = []

    all_results.extend(check_required_artifacts(output_dir))
    all_results.extend(check_graph_completeness(output_dir))
    all_results.extend(check_lkml_syntax(output_dir))
    all_results.extend(
        check_no_unsupported_in_lkml(output_dir, unsupported_field_names)
    )
    all_results.extend(check_no_duplicate_identifiers(output_dir))
    all_results.extend(
        check_risky_items_have_decisions(
            unsupported_field_names, decision_log_object_ids
        )
    )
    all_results.extend(
        check_llm_decisions_have_audit_records(
            llm_decision_ids, audit_record_decision_ids
        )
    )
    all_results.extend(check_no_sensitive_in_reports(output_dir))
    all_results.extend(check_no_aggregates_in_dimensions(output_dir))

    passed = all(r.status != "fail" for r in all_results)
    report = ValidationReport(passed=passed, checks=all_results)

    _write_validation_report(output_dir, report)
    return report


def _write_validation_report(
    output_dir: Path,
    report: ValidationReport,
) -> None:
    """Write the validation report markdown file."""
    reports_dir = output_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    status_str = "PASSED" if report.passed else "FAILED"
    lines = [f"# Validation Report\n\n**Status: {status_str}**\n"]

    fails = [r for r in report.checks if r.status == "fail"]
    warns = [r for r in report.checks if r.status == "warn"]
    passes = [r for r in report.checks if r.status == "pass"]

    if fails:
        lines.append(f"## Failures ({len(fails)})\n")
        for r in fails:
            lines.append(f"- **{r.name}**: {r.details}")
        lines.append("")

    if warns:
        lines.append(f"## Warnings ({len(warns)})\n")
        for r in warns:
            lines.append(f"- **{r.name}**: {r.details}")
        lines.append("")

    lines.append(f"## Passed ({len(passes)})\n")
    for r in passes:
        lines.append(f"- {r.name}")
    lines.append("")

    (reports_dir / "validation_report.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )
