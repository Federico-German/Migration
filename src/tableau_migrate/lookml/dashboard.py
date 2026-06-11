"""Dashboard LookML renderer: converts NormalizedDashboard to .dashboard.lkml."""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from tableau_migrate.semantic.models import (
    NormalizedDashboard,
    NormalizedDatasource,
    NormalizedWorksheet,
)

_MARK_TYPE_MAP: Dict[str, str] = {
    "bar": "looker_bar",
    "line": "looker_line",
    "area": "looker_area",
    "pie": "looker_pie",
    "square": "looker_grid",
    "circle": "looker_scatter",
    "text": "single_value",
    "map": "looker_map",
    "polygon": "looker_map",
    "shape": "looker_scatter",
    "gantt bar": "looker_column",
    "ganttbar": "looker_column",
}

_FALLBACK_VIZ_TYPE = "looker_column"


def map_mark_type(
    mark_type: Optional[str],
) -> Tuple[str, Optional[str]]:
    """Map a Tableau mark type string to a Looker visualization type.

    Returns a tuple of (looker_viz_type, comment_or_None).
    A comment is returned when the mapping uses the fallback value.
    """
    if mark_type is None:
        return (
            _FALLBACK_VIZ_TYPE,
            "# Original Tableau mark: unknown — verify visualization type",
        )
    key = mark_type.lower()
    if key in _MARK_TYPE_MAP:
        return (_MARK_TYPE_MAP[key], None)
    return (
        _FALLBACK_VIZ_TYPE,
        f"# Original Tableau mark: {mark_type} — verify visualization type",
    )


class DashboardArtifact(BaseModel):
    """Result of rendering a single dashboard to LookML."""

    dashboard_name: str
    content: str
    warnings: List[str] = Field(default_factory=list)


def render_dashboard(
    dashboard: NormalizedDashboard,
    worksheets: List[NormalizedWorksheet],
    datasources: List[NormalizedDatasource],
    model_name: str = "migrated",
) -> DashboardArtifact:
    """Render a NormalizedDashboard to a .dashboard.lkml string.

    Args:
        dashboard: The dashboard to render.
        worksheets: All normalized worksheets in the semantic layer.
        datasources: All normalized datasources (used for field lookup).
        model_name: The LookML model name to reference in each element.

    Returns:
        A DashboardArtifact with the rendered content and any warnings.
    """
    warnings: List[str] = []

    ws_by_label: Dict[str, NormalizedWorksheet] = {
        ws.label: ws for ws in worksheets
    }

    field_lookup = _build_field_lookup(datasources)

    lines: List[str] = []
    lines.append(f"- dashboard: {dashboard.name}")
    lines.append(f"  title: \"{dashboard.label}\"")
    lines.append("  layout: newspaper")
    lines.append("")
    lines.append("  elements:")

    for ws_label in dashboard.worksheet_names:
        ws = ws_by_label.get(ws_label)
        if ws is None:
            warnings.append(
                f"Worksheet {ws_label!r} referenced by dashboard "
                f"{dashboard.name!r} not found in normalized model; skipped."
            )
            continue

        viz_type, comment = map_mark_type(ws.mark_type)

        explore = _resolve_explore(ws, datasources)

        resolved_fields = _resolve_fields(
            ws.used_field_names, ws.datasource_name, field_lookup
        )

        if comment:
            lines.append(f"  - title: \"{ws.label}\"  {comment}")
        else:
            lines.append(f"  - title: \"{ws.label}\"")
        lines.append(f"    name: {ws.name}")
        lines.append(f"    model: {model_name}")
        lines.append(f"    explore: {explore}")
        lines.append(f"    type: {viz_type}")
        if resolved_fields:
            lines.append("    fields: [")
            for field_ref in resolved_fields:
                lines.append(f"      {field_ref},")
            lines.append("    ]")
        lines.append("")

    return DashboardArtifact(
        dashboard_name=dashboard.name,
        content="\n".join(lines),
        warnings=warnings,
    )


def _build_field_lookup(
    datasources: List[NormalizedDatasource],
) -> Dict[str, Dict[str, Tuple[str, str]]]:
    """Build a per-datasource mapping of bracket names to qualified field refs.

    Returns:
        {datasource_name: {bracket_name: (view_name, field_name)}}
        where bracket_name is like "[Revenue]" or "[Revenue]" stripped.
    """
    lookup: Dict[str, Dict[str, Tuple[str, str]]] = {}
    for ds in datasources:
        ds_lookup: Dict[str, Tuple[str, str]] = {}
        for f in ds.fields:
            if f.is_parameter:
                continue
            if f.original_tableau_name:
                raw = f.original_tableau_name
                ds_lookup[raw] = (ds.name, f.name)
                ds_lookup[_strip_brackets(raw)] = (ds.name, f.name)
            ds_lookup[f"[{f.label}]"] = (ds.name, f.name)
            ds_lookup[f.label] = (ds.name, f.name)
        lookup[ds.name] = ds_lookup
    return lookup


def _resolve_explore(
    ws: NormalizedWorksheet,
    datasources: List[NormalizedDatasource],
) -> str:
    """Return the explore name for a worksheet.

    Looks up the datasource by name (matching the raw Tableau datasource name
    stored in ws.datasource_name against both ds.name and ds.label).
    Falls back to the datasource_name as-is if no match found.
    """
    if not ws.datasource_name:
        return "unknown"

    raw_ds_name = ws.datasource_name
    for ds in datasources:
        if ds.label == raw_ds_name or ds.name == raw_ds_name:
            return ds.name

    return raw_ds_name


def _resolve_fields(
    used_field_names: List[str],
    datasource_name: Optional[str],
    field_lookup: Dict[str, Dict[str, Tuple[str, str]]],
) -> List[str]:
    """Resolve raw bracket field names to qualified view.field references.

    Skips parameter fields (they are excluded from the lookup).
    """
    resolved: List[str] = []
    seen: set = set()

    for raw_name in used_field_names:
        ref = _lookup_field(raw_name, datasource_name, field_lookup)
        if ref and ref not in seen:
            resolved.append(ref)
            seen.add(ref)

    return resolved


def _lookup_field(
    raw_name: str,
    datasource_name: Optional[str],
    field_lookup: Dict[str, Dict[str, Tuple[str, str]]],
) -> Optional[str]:
    """Try to resolve a single raw field name to a qualified reference."""
    stripped = _strip_brackets(raw_name)

    if datasource_name and datasource_name in field_lookup:
        ds_map = field_lookup[datasource_name]
        if raw_name in ds_map:
            view, field = ds_map[raw_name]
            return f"{view}.{field}"
        if stripped in ds_map:
            view, field = ds_map[stripped]
            return f"{view}.{field}"

    for ds_map in field_lookup.values():
        if raw_name in ds_map:
            view, field = ds_map[raw_name]
            return f"{view}.{field}"
        if stripped in ds_map:
            view, field = ds_map[stripped]
            return f"{view}.{field}"

    return None


def _strip_brackets(name: str) -> str:
    """Remove surrounding Tableau bracket notation: '[Sales]' → 'Sales'."""
    if name.startswith("[") and name.endswith("]"):
        return name[1:-1]
    return name
