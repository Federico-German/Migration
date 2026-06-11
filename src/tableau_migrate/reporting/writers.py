"""Migration reporting: write all required artifacts to the output directory."""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel

from tableau_migrate.decisions.engine import (
    MigrationDecisionLogEntry,
    UnsupportedFeatureEntry,
)
from tableau_migrate.llm.audit import LLMAuditRecord

# ---------------------------------------------------------------------------
# Sensitive pattern detection (for report scrubbing)
# ---------------------------------------------------------------------------

_SENSITIVE_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{8,}", re.IGNORECASE),
    re.compile(r"[a-z]+://[^\s]+"),
    re.compile(r"password\s*=\s*\S+", re.IGNORECASE),
    re.compile(r"hunter\d+", re.IGNORECASE),
]

# Known sensitive field names whose raw values should be scrubbed
_SENSITIVE_FIELD_NAMES = {
    "password", "api_key", "token", "secret",
    "connection_string", "server", "host", "hostname",
    "user", "username", "email", "dbname",
}


def _scrub(text: str) -> str:
    """Remove obvious sensitive patterns from a report string."""
    for pattern in _SENSITIVE_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


# ---------------------------------------------------------------------------
# Run result model
# ---------------------------------------------------------------------------

class MigrationRunResult(BaseModel):
    """All data produced by a migration run, ready to be written as reports."""

    output_dir: Path
    decision_log: List[MigrationDecisionLogEntry] = []
    unsupported_features: List[UnsupportedFeatureEntry] = []
    field_mappings: List[Dict[str, Any]] = []
    warnings: Dict[str, List[str]] = {}
    semantic_graph_json: str = ""
    inventory_json: str = ""
    normalized_model_json: str = ""
    reasoning_log_json: str = ""
    lkml_artifacts: Dict[str, str] = {}
    llm_audit_records: Optional[List[LLMAuditRecord]] = None

    model_config = {"arbitrary_types_allowed": True}


# ---------------------------------------------------------------------------
# Writer helpers
# ---------------------------------------------------------------------------

def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _render_decision_log(entries: List[MigrationDecisionLogEntry]) -> str:
    lines = ["# Decision Log\n"]
    for e in entries:
        lines.append(f"## {e.original_name} (`{e.object_id}`)\n")
        lines.append(f"- **decision**: {e.decision}")
        lines.append(f"- **confidence**: {e.confidence}")
        lines.append(f"- **reason**: {e.reason}")
        lines.append(f"- **assumptions**: {e.assumptions or '(none)'}")
        lines.append(f"- **source**: {e.source}")
        if e.provider:
            lines.append(f"- **provider**: {e.provider}")
        if e.model:
            lines.append(f"- **model**: {e.model}")
        lines.append("")
    return _scrub("\n".join(lines))


def _render_unsupported_features(
    entries: List[UnsupportedFeatureEntry],
) -> str:
    lines = ["# Unsupported Features\n"]
    for e in entries:
        lines.append(f"## {e.source_object_id}\n")
        lines.append(f"- **feature_type**: {e.feature_type}")
        lines.append(f"- **source_object**: {e.source_object_id}")
        lines.append(f"- **reason**: {e.reason}")
        lines.append(
            f"- **recommended_next_action**: {e.recommended_next_action}")
        lines.append("")
    return _scrub("\n".join(lines))


def _render_migration_report(
    warnings: Dict[str, List[str]],
    n_fields: int,
    n_unsupported: int,
    n_dashboards: int = 0,
) -> str:
    lines = ["# Migration Report\n"]
    lines.append(f"- Total fields processed: {n_fields}")
    lines.append(f"- Unsupported fields: {n_unsupported}")
    if n_dashboards > 0:
        lines.append(f"- Dashboards generated: {n_dashboards}")
    lines.append("")
    if warnings:
        lines.append("## Warnings by Stage\n")
        for stage, msgs in sorted(warnings.items()):
            lines.append(f"### {stage}\n")
            for msg in msgs:
                lines.append(f"- {msg}")
            lines.append("")
    return _scrub("\n".join(lines))


def _render_warnings(warnings: Dict[str, List[str]]) -> str:
    lines = ["# Warnings\n"]
    for stage, msgs in sorted(warnings.items()):
        lines.append(f"## {stage}\n")
        for msg in msgs:
            lines.append(f"- {msg}")
        lines.append("")
    return _scrub("\n".join(lines))


def _render_field_mapping_csv(
    mappings: List[Dict[str, Any]],
) -> str:
    import io as _io
    buf = _io.StringIO()
    cols = [
        "tableau_name", "normalized_name", "target_lookml_object",
        "classification", "confidence", "status",
    ]
    writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    writer.writeheader()
    for row in mappings:
        writer.writerow({k: row.get(k, "") for k in cols})
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Main writer
# ---------------------------------------------------------------------------

def write_run_artifacts(result: MigrationRunResult) -> None:
    """Write all required migration artifacts to ``result.output_dir``.

    Args:
        result: A MigrationRunResult containing all data to write.
    """
    out = result.output_dir

    # Reports
    _write(
        out / "reports" / "decision_log.md",
        _render_decision_log(result.decision_log),
    )
    _write(
        out / "reports" / "unsupported_features.md",
        _render_unsupported_features(result.unsupported_features),
    )
    n_dashboards = sum(
        1 for k in result.lkml_artifacts if k.endswith(".dashboard.lkml")
    )
    _write(
        out / "reports" / "migration_report.md",
        _render_migration_report(
            result.warnings,
            n_fields=len(result.field_mappings),
            n_unsupported=len(result.unsupported_features),
            n_dashboards=n_dashboards,
        ),
    )
    _write(
        out / "reports" / "warnings.md",
        _render_warnings(result.warnings),
    )
    _write(
        out / "reports" / "field_mapping.csv",
        _render_field_mapping_csv(result.field_mappings),
    )
    # Validation report — only write placeholder if the validate phase
    # hasn't already produced a real report (avoid overwriting it).
    vr_path = out / "reports" / "validation_report.md"
    if not vr_path.exists():
        _write(
            vr_path,
            "# Validation Report\n\n_Pending validation run._\n",
        )

    # JSON intermediates
    _write(out / "semantic_graph.json", result.semantic_graph_json)
    _write(out / "inventory.json", result.inventory_json)
    _write(
        out / "normalized_semantic_model.json",
        result.normalized_model_json,
    )
    if result.reasoning_log_json:
        _write(out / "reasoning_log.json", result.reasoning_log_json)

    # LookML artifacts (generate phase output)
    for filename, content in result.lkml_artifacts.items():
        _write(out / "lookml" / filename, content)

    # LLM audit log (only when LLM was used)
    if result.llm_audit_records is not None:
        records_data = [r.model_dump() for r in result.llm_audit_records]
        _write(
            out / "llm" / "llm_audit_log.json",
            json.dumps(records_data, indent=2),
        )
