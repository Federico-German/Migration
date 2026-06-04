"""Individual validation checks, each returning a ValidationResult."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from pydantic import BaseModel

# Sentinel patched in tests
_llm_provider = None

REQUIRED_ARTIFACTS = [
    "reports/migration_report.md",
    "reports/decision_log.md",
    "reports/field_mapping.csv",
    "reports/unsupported_features.md",
    "reports/warnings.md",
    "semantic_graph.json",
    "inventory.json",
    "normalized_semantic_model.json",
]

_SENSITIVE_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{8,}", re.IGNORECASE),
    re.compile(r"[a-z]+://[^\s]+"),
    re.compile(r"password\s*=\s*\S+", re.IGNORECASE),
    re.compile(r"hunter\d+", re.IGNORECASE),
]


class ValidationResult(BaseModel):
    """The outcome of a single validation check."""

    name: str
    status: str  # 'pass' | 'fail' | 'warn'
    details: str = ""

    model_config = {"frozen": True}


def check_required_artifacts(output_dir: Path) -> List[ValidationResult]:
    """Check that all required artifacts exist."""
    results = []
    for rel in REQUIRED_ARTIFACTS:
        path = output_dir / rel
        if path.exists():
            results.append(ValidationResult(
                name=f"artifact:{rel}",
                status="pass",
                details=f"{rel} exists.",
            ))
        else:
            results.append(ValidationResult(
                name=f"artifact:{rel}",
                status="fail",
                details=f"Required artifact missing: {rel}",
            ))
    return results


def check_graph_completeness(output_dir: Path) -> List[ValidationResult]:
    """Check that all datasources in the normalized model appear in the graph."""
    results = []
    model_path = output_dir / "normalized_semantic_model.json"
    graph_path = output_dir / "semantic_graph.json"

    if not model_path.exists() or not graph_path.exists():
        return results

    try:
        model = json.loads(model_path.read_text())
        graph = json.loads(graph_path.read_text())
    except (json.JSONDecodeError, OSError):
        return results

    graph_node_ids = {n.get("id", "") for n in graph.get("nodes", [])}
    for ds in model.get("datasources", []):
        ds_id = ds.get("id", "")
        ds_name = ds.get("name", ds_id)
        if ds_id in graph_node_ids:
            results.append(ValidationResult(
                name=f"graph:datasource:{ds_id}",
                status="pass",
                details=f"Datasource '{ds_name}' found in graph.",
            ))
        else:
            results.append(ValidationResult(
                name=f"graph:datasource:{ds_id}",
                status="fail",
                details=(
                    f"Datasource '{ds_name}' ({ds_id}) present in "
                    "normalized model but missing from graph."
                ),
            ))
    return results


def check_lkml_syntax(output_dir: Path) -> List[ValidationResult]:
    """Basic brace-balance sanity check on all .lkml files."""
    results = []
    views_dir = output_dir / "lookml" / "views"
    models_dir = output_dir / "lookml" / "models"

    lkml_files: List[Path] = []
    if views_dir.exists():
        lkml_files.extend(views_dir.glob("*.lkml"))
    if models_dir.exists():
        lkml_files.extend(models_dir.glob("*.lkml"))

    for lkml_file in sorted(lkml_files):
        content = lkml_file.read_text(errors="replace")
        opens = content.count("{")
        closes = content.count("}")
        if opens == closes:
            results.append(ValidationResult(
                name=f"lkml_syntax:{lkml_file.name}",
                status="pass",
                details=f"{lkml_file.name}: brace balance OK.",
            ))
        else:
            results.append(ValidationResult(
                name=f"lkml_syntax:{lkml_file.name}",
                status="fail",
                details=(
                    f"Malformed LookML in '{lkml_file.name}': "
                    f"{opens} open braces, {closes} close braces."
                ),
            ))
    return results


def check_no_unsupported_in_lkml(
    output_dir: Path,
    unsupported_field_names: Optional[List[Dict[str, Any]]] = None,
) -> List[ValidationResult]:
    """Check that no unsupported field names appear as LookML blocks."""
    results = []
    if not unsupported_field_names:
        return results

    views_dir = output_dir / "lookml" / "views"
    if not views_dir.exists():
        return results

    for entry in unsupported_field_names:
        fname = entry.get("field_name", "")
        view = entry.get("view_name", "")
        view_file = views_dir / f"{view}.view.lkml"
        if not view_file.exists():
            continue
        content = view_file.read_text(errors="replace")
        pattern = re.compile(
            r"(dimension|measure|dimension_group):\s+" +
            re.escape(fname) + r"\s*\{",
            re.IGNORECASE,
        )
        if pattern.search(content):
            results.append(ValidationResult(
                name=f"unsupported_in_lkml:{view}.{fname}",
                status="fail",
                details=(
                    f"Unsupported field '{fname}' found as LookML block "
                    f"in '{view}.view.lkml'."
                ),
            ))
        else:
            results.append(ValidationResult(
                name=f"unsupported_in_lkml:{view}.{fname}",
                status="pass",
                details=f"Unsupported field '{fname}' correctly excluded.",
            ))
    return results


def check_no_duplicate_identifiers(output_dir: Path) -> List[ValidationResult]:
    """Check for duplicate identifiers within each LookML view file."""
    results = []
    views_dir = output_dir / "lookml" / "views"
    if not views_dir.exists():
        return results

    block_re = re.compile(
        r"(dimension|measure|dimension_group):\s+(\w+)\s*\{",
        re.IGNORECASE,
    )
    for view_file in sorted(views_dir.glob("*.view.lkml")):
        content = view_file.read_text(errors="replace")
        names: List[str] = block_re.findall(content)
        idents = [n[1] for n in names]
        seen: Set[str] = set()
        dups: Set[str] = set()
        for ident in idents:
            if ident in seen:
                dups.add(ident)
            seen.add(ident)
        if dups:
            for dup in sorted(dups):
                results.append(ValidationResult(
                    name=f"duplicate_identifier:{view_file.stem}.{dup}",
                    status="fail",
                    details=(
                        f"Duplicate identifier '{dup}' in "
                        f"'{view_file.name}'."
                    ),
                ))
        else:
            results.append(ValidationResult(
                name=f"duplicate_identifier:{view_file.stem}",
                status="pass",
                details=f"No duplicates in '{view_file.name}'.",
            ))
    return results


def check_risky_items_have_decisions(
    unsupported_field_names: Optional[List[Dict[str, Any]]] = None,
    decision_log_object_ids: Optional[Set[str]] = None,
) -> List[ValidationResult]:
    """Check that every risky/unsupported item has a decision-log entry."""
    results = []
    if not unsupported_field_names:
        return results

    decision_ids = decision_log_object_ids or set()
    for entry in unsupported_field_names:
        fname = entry.get("field_name", "")
        is_risky = entry.get("high_risk", False)
        if not is_risky:
            continue
        if fname in decision_ids:
            results.append(ValidationResult(
                name=f"decision_coverage:{fname}",
                status="pass",
                details=f"Risky field '{fname}' has a decision-log entry.",
            ))
        else:
            results.append(ValidationResult(
                name=f"decision_coverage:{fname}",
                status="fail",
                details=(
                    f"Risky field '{fname}' has no matching decision-log entry."
                ),
            ))
    return results


def check_llm_decisions_have_audit_records(
    llm_decision_ids: Optional[Set[str]] = None,
    audit_record_decision_ids: Optional[Set[str]] = None,
) -> List[ValidationResult]:
    """Check that LLM-assisted decisions have matching audit records."""
    results = []
    llm_ids = llm_decision_ids or set()
    audit_ids = audit_record_decision_ids or set()

    for did in sorted(llm_ids):
        if did in audit_ids:
            results.append(ValidationResult(
                name=f"llm_audit:{did}",
                status="pass",
                details=f"LLM decision '{did}' has a matching audit record.",
            ))
        else:
            results.append(ValidationResult(
                name=f"llm_audit:{did}",
                status="fail",
                details=(
                    f"LLM-assisted decision '{did}' has no matching "
                    "audit record."
                ),
            ))
    return results


def check_no_aggregates_in_dimensions(
    output_dir: Path,
) -> List[ValidationResult]:
    """Check that no dimension blocks contain aggregate function calls."""
    from tableau_migrate.lookml.agg_utils import _AGG_FUNCTION_RE

    results: List[ValidationResult] = []
    views_dir = output_dir / "lookml" / "views"
    if not views_dir.exists():
        return results

    # (?:\$\{[^}]*\}|[^}])* allows ${field} refs without stopping at their }
    dim_block_re = re.compile(
        r"dimension:\s+(\w+)\s*\{((?:\$\{[^}]*\}|[^}])*)\}",
        re.DOTALL,
    )
    sql_line_re = re.compile(r"sql:\s*(.+?);;", re.DOTALL)

    for lkml_file in sorted(views_dir.glob("*.lkml")):
        content = lkml_file.read_text(errors="replace")
        for dim_match in dim_block_re.finditer(content):
            dim_name = dim_match.group(1)
            block_body = dim_match.group(2)
            sql_match = sql_line_re.search(block_body)
            if not sql_match:
                continue
            sql_text = sql_match.group(1)
            agg_hit = _AGG_FUNCTION_RE.search(sql_text)
            if agg_hit:
                results.append(ValidationResult(
                    name=(
                        f"no_agg_in_dim:"
                        f"{lkml_file.stem}.{dim_name}"
                    ),
                    status="fail",
                    details=(
                        f"Aggregate function "
                        f"'{agg_hit.group(1).upper()}' "
                        f"found in dimension "
                        f"'{dim_name}' in "
                        f"'{lkml_file.name}'."
                    ),
                ))
            else:
                results.append(ValidationResult(
                    name=(
                        f"no_agg_in_dim:"
                        f"{lkml_file.stem}.{dim_name}"
                    ),
                    status="pass",
                    details=(
                        f"Dimension '{dim_name}' in "
                        f"'{lkml_file.name}' has no "
                        f"aggregate functions."
                    ),
                ))
    return results


def check_no_sensitive_in_reports(output_dir: Path) -> List[ValidationResult]:
    """Check that no sensitive patterns appear in report files."""
    results = []
    reports_dir = output_dir / "reports"
    if not reports_dir.exists():
        return results

    for report_file in sorted(reports_dir.glob("*")):
        content = report_file.read_text(errors="replace")
        found = False
        for pattern in _SENSITIVE_PATTERNS:
            if pattern.search(content):
                found = True
                break
        if found:
            results.append(ValidationResult(
                name=f"no_secrets:{report_file.name}",
                status="fail",
                details=(
                    f"Sensitive pattern detected in '{report_file.name}'. "
                    "[value redacted]"
                ),
            ))
        else:
            results.append(ValidationResult(
                name=f"no_secrets:{report_file.name}",
                status="pass",
                details=f"No sensitive patterns in '{report_file.name}'.",
            ))
    return results
