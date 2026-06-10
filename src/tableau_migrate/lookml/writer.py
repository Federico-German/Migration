"""LookML project writer: persists rendered views and model to disk."""
from __future__ import annotations

from pathlib import Path

from tableau_migrate.semantic.models import NormalizedSemanticLayer
from tableau_migrate.lookml.renderer import render_view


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

    model_content = _render_model(normalized.name, view_names)
    model_file = models_dir / "migrated.model.lkml"
    model_file.write_text(model_content, encoding="utf-8")


def _render_model(model_name: str, view_names: list) -> str:
    """Render a minimal LookML model file."""
    lines = ["connection: \"YOUR_CONNECTION_NAME\"", ""]
    for vn in sorted(view_names):
        lines.append(f"include: \"/views/{vn}.view.lkml\"")
    lines.append("")
    for vn in sorted(view_names):
        lines.append(f"explore: {vn} {{")
        lines.append(f"  label: \"{vn.replace('_', ' ').title()}\"")
        lines.append("}")
        lines.append("")
    return "\n".join(lines)
