"""LookML renderer: converts a NormalizedDatasource into LookML view content."""
from __future__ import annotations

import re
from typing import List

from pydantic import BaseModel

from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField, NormalizedHierarchy
from tableau_migrate.calculations.translator import translate_formula
from tableau_migrate.lookml.agg_utils import _has_aggregate_function
from tableau_migrate.agent.baseline import _infer_measure_type
from tableau_migrate.semantic.normalize import _strip_brackets, normalize_identifier

# Sentinel patched in tests to detect accidental LLM calls
_llm_provider = None

# ---------------------------------------------------------------------------
# Datatype → LookML type mappings
# ---------------------------------------------------------------------------

_DIMENSION_TYPE_MAP = {
    "string": "string",
    "integer": "number",
    "real": "number",
    "boolean": "yesno",
    "date": None,      # → dimension_group
    "datetime": None,  # → dimension_group
}

_MEASURE_TYPE_MAP = {
    "integer": "sum",
    "real": "sum",
    "string": "count_distinct",
}

_UNSUPPORTED_FORMULA_RE = re.compile(
    r"\b(RUNNING_TOTAL|WINDOW_SUM|WINDOW_AVG|WINDOW_MIN|WINDOW_MAX"
    r"|RANK|RANK_UNIQUE|RANK_DENSE|INDEX|SIZE|FIRST|LAST|LOOKUP"
    r"|PREVIOUS_VALUE|SCRIPT_STR|SCRIPT_INT|SCRIPT_REAL|SCRIPT_BOOL)\s*\(",
    re.IGNORECASE,
)
_LOD_RE = re.compile(r"\{\s*(FIXED|INCLUDE|EXCLUDE)\b", re.IGNORECASE)


class ViewArtifact(BaseModel):
    """The result of rendering a single LookML view."""

    view_name: str
    content: str
    excluded_fields: List[str] = []

    model_config = {"frozen": True, "extra": "ignore"}


def render_view(ds: NormalizedDatasource) -> ViewArtifact:
    """Render a LookML view file for a normalized datasource.

    Args:
        ds: The NormalizedDatasource to render.

    Returns:
        A ViewArtifact with the full LookML content and a list of excluded fields.
    """
    lines: List[str] = []
    excluded: List[str] = []

    if ds.db_schema and ds.table_name:
        sql_table_name = f"{ds.db_schema}.{ds.table_name}"
    elif ds.table_name:
        sql_table_name = ds.table_name
    else:
        sql_table_name = ds.name

    all_params = all(f.is_parameter for f in ds.fields) if ds.fields else False

    lines.append(f"view: {ds.name} {{")
    if ds.custom_sql:
        lines.append("  derived_table: {")
        lines.append(f"    sql: {ds.custom_sql} ;;")
        lines.append("  }")
    elif not all_params:
        lines.append(f"  sql_table_name: {sql_table_name} ;;")
    lines.append("")

    # Hierarchy set: blocks before fields
    for hier in ds.hierarchies:
        lines.extend(_render_set_block(hier))
        lines.append("")

    # Parameters first, then regular fields
    for field in ds.fields:
        if field.is_parameter:
            lines.extend(_render_parameter(field))
            lines.append("")

    drill_fields_line = _make_drill_fields_line(ds.hierarchies)

    for field in ds.fields:
        if field.is_parameter:
            continue
        if field.calculation_class == "bin":
            rendered = _render_bin_field(field)
            lines.extend(rendered)
            lines.append("")
            continue
        rendered, excl = _render_field(
            field, drill_fields_line=drill_fields_line)
        if excl:
            excluded.append(field.name)
        else:
            lines.extend(rendered)
            lines.append("")

    lines.append("}")

    return ViewArtifact(
        view_name=ds.name,
        content="\n".join(lines),
        excluded_fields=excluded,
    )


# ---------------------------------------------------------------------------
# Parameter rendering
# ---------------------------------------------------------------------------

_PARAM_TYPE_MAP: dict[str, str] = {
    "integer": "number",
    "real": "number",
    "string": "string",
    "date": "date",
    "datetime": "date_time",
    "boolean": "yesno",
}


def _render_parameter(field: NormalizedField) -> List[str]:
    """Render a LookML parameter block for a parameter NormalizedField."""
    datatype = (field.datatype or "string").lower()
    lkml_type = _PARAM_TYPE_MAP.get(datatype, "string")
    lines: List[str] = [
        f"  parameter: {field.name} {{",
        f"    label: \"{field.label}\"",
        f"    type: {lkml_type}",
    ]
    if field.param_default_value is not None:
        lines.append(f"    default_value: \"{field.param_default_value}\"")
    if field.param_allowed_values:
        for val in field.param_allowed_values:
            lines.append("    allowed_value: {")
            lines.append(f"      value: \"{val}\"")
            lines.append("    }")
    lines.append("  }")
    return lines


def _is_unsupported(field: NormalizedField) -> bool:
    """Return True if the field's formula marks it as unsupported."""
    if field.formula is None:
        return False
    if _UNSUPPORTED_FORMULA_RE.search(field.formula):
        return True
    if _LOD_RE.search(field.formula):
        return True
    return False


def _make_drill_fields_line(hierarchies: List[NormalizedHierarchy]) -> str:
    """Build the drill_fields line value for measure blocks."""
    if not hierarchies:
        return ""
    refs = ", ".join(f"{h.name}_drill*" for h in hierarchies)
    return f"drill_fields: [{refs}]"


def _render_set_block(hier: NormalizedHierarchy) -> List[str]:
    """Render a LookML set: block for a hierarchy."""
    fields_csv = ", ".join(hier.field_names)
    return [
        f"  set: {hier.name}_drill {{",
        f"    fields: [{fields_csv}]",
        "  }",
    ]


def _render_field(field: NormalizedField, drill_fields_line: str = "") -> tuple[List[str], bool]:
    """Render a single field as LookML lines.

    Returns:
        (lines, is_excluded) — lines to emit and whether the field was excluded.
    """
    datatype = (field.datatype or "string").lower()
    role = (field.role or "dimension").lower()

    # --- Unsupported calculated fields ---
    if _is_unsupported(field):
        return [], True

    # --- Calculated fields with a formula (supported) ---
    if field.formula is not None:
        return _render_calculated_field(field, drill_fields_line=drill_fields_line)

    # --- Date / datetime → dimension_group ---
    if datatype in ("date", "datetime"):
        return _render_date_dimension_group(field), False

    # --- Measures ---
    if role == "measure":
        lkml_type = _infer_measure_type(
            datatype,
            aggregation=getattr(field, "aggregation", None),
            name=field.name,
        )
        lines = [
            f"  measure: {field.name} {{",
            f"    label: \"{field.label}\"",
            f"    type: {lkml_type}",
            f"    sql: ${{TABLE}}.{field.name} ;;",
        ]
        if drill_fields_line:
            lines.append(f"    {drill_fields_line}")
        lines.append("  }")
        return lines, False

    # --- Dimensions (default) ---
    lkml_type = _DIMENSION_TYPE_MAP.get(datatype, "string")
    lines = [
        f"  dimension: {field.name} {{",
        f"    label: \"{field.label}\"",
        f"    type: {lkml_type}",
        f"    sql: ${{TABLE}}.{field.name} ;;",
        "  }",
    ]
    return lines, False


def _render_bin_field(field: NormalizedField) -> List[str]:
    """Render a bin calculated field as a LookML tier or number dimension."""
    # Derive the source column name from formula (preferred) or field name.
    raw_source = _strip_brackets(field.formula or field.name)
    source = normalize_identifier(raw_source)

    if field.bin_size_parameter is not None:
        # Dynamic bin: type number + liquid SQL
        param_name = normalize_identifier(
            field.bin_size_parameter.split(".")[-1].strip("[]")
        )
        sql = (
            f"FLOOR(${{TABLE}}.{source} / "
            f"{{% parameter {param_name} %}}) * "
            f"{{% parameter {param_name} %}}"
        )
        return [
            f"  dimension: {field.name} {{",
            f"    label: \"{field.label}\"",
            "    type: number",
            f"    sql: {sql} ;;",
            "  }",
        ]
    else:
        # Static bin: type tier
        bin_size = field.bin_size or 1.0
        bin_peg = field.bin_peg or 0.0
        # Generate 6 tier boundaries starting from peg
        tiers = [bin_peg + i * bin_size for i in range(7)]
        tiers_str = ", ".join(
            str(int(t)) if t == int(t) else str(t) for t in tiers
        )
        return [
            f"  dimension: {field.name} {{",
            f"    label: \"{field.label}\"",
            "    type: tier",
            f"    tiers: [{tiers_str}]",
            "    style: integer",
            f"    sql: ${{TABLE}}.{source} ;;",
            "  }",
        ]


def _render_date_dimension_group(field: NormalizedField) -> List[str]:
    return [
        f"  dimension_group: {field.name} {{",
        f"    label: \"{field.label}\"",
        "    type: time",
        "    timeframes: [raw, date, week, month, quarter, year]",
        f"    sql: ${{TABLE}}.{field.name} ;;",
        "  }",
    ]


def _render_calculated_field(
    field: NormalizedField,
    drill_fields_line: str = "",
) -> tuple[List[str], bool]:
    """Render a supported calculated field."""
    result = translate_formula(field.formula or "")
    if result.status != "supported" or result.sql_candidate is None:
        return [], True

    role = (field.role or "dimension").lower()
    sql = _tableau_refs_to_lookml(result.sql_candidate)

    # Promote a dimension to measure only when the formula has aggregates
    # AND the result type is numeric. String-returning fields (e.g.
    # CASE WHEN SUM(...) THEN 'Yes' ELSE 'No') must stay as dimensions
    # because LookML measure does not support type: string.
    datatype = (field.datatype or "string").lower()
    is_numeric = datatype in ("real", "integer", "number")
    if _has_aggregate_function(result.sql_candidate) and is_numeric:
        role = "measure"

    if role == "measure":
        lines = [
            f"  measure: {field.name} {{",
            f"    label: \"{field.label}\"",
            "    type: number",
            f"    sql: {sql} ;;",
        ]
        if drill_fields_line:
            lines.append(f"    {drill_fields_line}")
        lines.append("  }")
    else:
        lines = [
            f"  dimension: {field.name} {{",
            f"    label: \"{field.label}\"",
            "    type: number",
            f"    sql: {sql} ;;",
            "  }",
        ]
    return lines, False


def _tableau_refs_to_lookml(sql: str) -> str:
    """Convert plain column refs in SQL to LookML ${field_name} references.

    Single-quoted string literals and liquid tags ({% ... %}) are protected
    from substitution via placeholders.
    """
    stashed: List[str] = []

    def _stash(m: re.Match) -> str:
        stashed.append(m.group(0))
        return f"__STASH_{len(stashed) - 1}__"

    # Protect single-quoted strings first, then liquid tags
    protected = re.sub(r"'[^']*'", _stash, sql)
    protected = re.sub(r"\{%[^%]*%\}", _stash, protected)

    def replace(m: re.Match) -> str:
        name = m.group(1)
        return f"${{{name}}}"

    converted = re.sub(
        r"\b([a-z][a-z0-9_]*)\b(?!\s*\()", replace, protected
    )

    # Restore stashed literals
    for i, original in enumerate(stashed):
        converted = converted.replace(f"__STASH_{i}__", original)

    return converted


# ---------------------------------------------------------------------------
# Model renderer (deterministic, no LLM)
# ---------------------------------------------------------------------------

def render_model(
    model_name: str,
    view_names: list,
    join_relationships=None,
    connection_name: str = "YOUR_CONNECTION_NAME",
) -> str:
    """Render a minimal LookML model file with optional join blocks.

    Args:
        model_name: The model name (used in the file header comment).
        view_names: All view names to include and expose as explores.
        join_relationships: Optional list of ``NormalizedJoinRelationship``
            objects to render inside each explore.
        connection_name: Value for the ``connection:`` declaration.

    Returns:
        A string containing valid LookML model file content.
    """
    from tableau_migrate.semantic.models import NormalizedJoinRelationship

    rels: list = join_relationships or []
    lines = [f'connection: "{connection_name}"', ""]
    for vn in sorted(view_names):
        lines.append(f'include: "/views/{vn}.view.lkml"')
    lines.append("")

    joins_by_explore: dict = {}
    for jr in rels:
        joins_by_explore.setdefault(jr.left_view, []).append(jr)

    for vn in sorted(view_names):
        explore_joins = joins_by_explore.get(vn, [])
        if explore_joins:
            lines.append(f"explore: {vn} {{")
            lines.append(f'  label: "{vn.replace("_", " ").title()}"')
            for jr in explore_joins:
                lines.append(f"  join: {jr.right_view} {{")
                lines.append(f"    type: {jr.join_type}")
                lines.append(f"    relationship: {jr.relationship}")
                lines.append(f"    sql_on: {jr.sql_on} ;;")
                lines.append("  }")
            lines.append("}")
        else:
            lines.append(f"explore: {vn} {{")
            lines.append(f'  label: "{vn.replace("_", " ").title()}"')
            lines.append("}")
        lines.append("")
    return "\n".join(lines)
