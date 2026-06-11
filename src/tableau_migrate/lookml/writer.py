"""LookML project writer: persists rendered views and model to disk."""
from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from tableau_migrate.lookml.dashboard import render_dashboard
from tableau_migrate.lookml.renderer import render_view
from tableau_migrate.semantic.models import (
    NormalizedJoinRelationship,
    NormalizedSemanticLayer,
)


def write_lookml_project(
    normalized: NormalizedSemanticLayer,
    output_dir: Path,
) -> None:
    """Write a LookML project to ``output_dir/lookml/``.

    Creates:
    - ``output_dir/lookml/models/migrated.model.lkml``
    - ``output_dir/lookml/views/<datasource_name>.view.lkml`` per datasource

    Args:
        normalized: The normalized workbook to render.
        output_dir: Root directory to write output under.
    """
    models_dir = output_dir / "lookml" / "models"
    views_dir = output_dir / "lookml" / "views"
    models_dir.mkdir(parents=True, exist_ok=True)
    views_dir.mkdir(parents=True, exist_ok=True)

    view_names = []
    for ds in normalized.datasources:
        artifact = render_view(ds)
        view_file = views_dir / f"{ds.name}.view.lkml"
        view_file.write_text(artifact.content, encoding="utf-8")
        view_names.append(ds.name)

    model_content = _render_model(
        normalized.name,
        view_names,
        join_relationships=list(normalized.join_relationships),
    )
    model_file = models_dir / "migrated.model.lkml"
    model_file.write_text(model_content, encoding="utf-8")

    if normalized.dashboards:
        dashboards_dir = output_dir / "lookml" / "dashboards"
        dashboards_dir.mkdir(parents=True, exist_ok=True)
        for db in normalized.dashboards:
            artifact = render_dashboard(
                db,
                list(normalized.worksheets),
                list(normalized.datasources),
            )
            db_file = dashboards_dir / f"{db.name}.dashboard.lkml"
            db_file.write_text(artifact.content, encoding="utf-8")


def _render_model(
    model_name: str,
    view_names: list,
    join_relationships: Optional[List[NormalizedJoinRelationship]] = None,
) -> str:
    """Render a minimal LookML model file with optional join blocks.

    Args:
        model_name: The model name (unused in body but kept for signature).
        view_names: All view names to include and expose.
        join_relationships: Optional list of join relationships to render
            inside the primary explore (keyed by left_view).
    """
    rels = join_relationships or []
    lines = ["connection: \"YOUR_CONNECTION_NAME\"", ""]
    for vn in sorted(view_names):
        lines.append(f"include: \"/views/{vn}.view.lkml\"")
    lines.append("")

    joins_by_explore: dict[str, List[NormalizedJoinRelationship]] = {}
    for jr in rels:
        joins_by_explore.setdefault(jr.left_view, []).append(jr)

    for vn in sorted(view_names):
        explore_joins = joins_by_explore.get(vn, [])
        if explore_joins:
            lines.append(f"explore: {vn} {{")
            lines.append(f"  label: \"{vn.replace('_', ' ').title()}\"")
            for jr in explore_joins:
                lines.append(f"  join: {jr.right_view} {{")
                lines.append(f"    type: {jr.join_type}")
                lines.append(
                    f"    relationship: {jr.relationship}"
                )
                lines.append(f"    sql_on: {jr.sql_on} ;;")
                lines.append("  }")
            lines.append("}")
        else:
            lines.append(f"explore: {vn} {{")
            lines.append(f"  label: \"{vn.replace('_', ' ').title()}\"")
            lines.append("}")
        lines.append("")
    return "\n".join(lines)
