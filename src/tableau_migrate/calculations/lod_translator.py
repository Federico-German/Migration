"""Deterministic translator for simple Tableau FIXED LOD expressions.

Handles formulas of the form::

    {FIXED [dim1], [dim2], ... : AGG([measure])}

where AGG is one of SUM, AVG, MIN, MAX, COUNT, COUNTD.  More complex
patterns (embedded LODs, INCLUDE/EXCLUDE, nested LODs) return None and
fall through to the LLM path.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


# Matches an entire simple FIXED LOD — anchored at both ends so that
# embedded LODs like "SUM([x]) / {FIXED [y] : SUM([z])}" do NOT match.
_SIMPLE_FIXED_LOD_RE = re.compile(
    r"^\{\s*FIXED\s+"
    r"((?:\[[^\]]+\]\s*(?:,\s*)?)+)"  # one or more [Dim] separated by commas
    r"\s*:\s*"
    r"(SUM|AVG|MIN|MAX|COUNT|COUNTD)"  # aggregate function
    r"\s*\(\s*"
    r"(\[[^\]]+\])"                    # single [Measure]
    r"\s*\)\s*\}$",
    re.IGNORECASE,
)

# Nested LOD guard: a second '{' anywhere inside the formula signals nesting.
_NESTED_LOD_RE = re.compile(r"\{[^}]*\{")

_AGG_PREFIX: dict[str, str] = {
    "SUM": "total",
    "AVG": "avg",
    "MIN": "min",
    "MAX": "max",
    "COUNT": "count",
    "COUNTD": "unique",
}


def _normalize(raw: str) -> str:
    """Strip brackets, lower-case, replace spaces/hyphens with underscores."""
    name = raw.strip().strip("[]").strip()
    name = re.sub(r"[\s\-]+", "_", name)
    name = re.sub(r"[^\w]", "", name)
    return name.lower()


@dataclass
class LodParseResult:
    """Structured result from parsing a simple FIXED LOD formula."""

    dimensions: list[str]          # normalized snake_case dimension names
    aggregate_fn: str              # uppercase: SUM, AVG, …
    measure: str                   # normalized snake_case measure name
    raw_dimensions: list[str] = field(default_factory=list)
    raw_measure: str = ""


def parse_simple_fixed_lod(formula: str) -> LodParseResult | None:
    """Parse a simple FIXED LOD expression into a structured result.

    Returns ``None`` if the formula does not match the simple pattern or
    contains nested LOD expressions.
    """
    stripped = formula.strip()

    # Reject nested LODs before regex (fast path)
    if _NESTED_LOD_RE.search(stripped):
        return None

    m = _SIMPLE_FIXED_LOD_RE.match(stripped)
    if not m:
        return None

    raw_dims_str, agg_fn_raw, raw_measure_str = m.group(1), m.group(2), m.group(3)

    # Split dimension list on commas, strip whitespace/brackets
    raw_dim_list = [
        d.strip().strip("[]").strip()
        for d in re.split(r"\s*,\s*", raw_dims_str.strip().rstrip(","))
        if d.strip()
    ]
    raw_measure = raw_measure_str.strip().strip("[]").strip()

    return LodParseResult(
        dimensions=[_normalize(d) for d in raw_dim_list],
        aggregate_fn=agg_fn_raw.upper(),
        measure=_normalize(raw_measure),
        raw_dimensions=raw_dim_list,
        raw_measure=raw_measure,
    )


def _agg_sql(agg_fn: str, col: str) -> str:
    """Render the aggregate SQL expression."""
    if agg_fn == "COUNTD":
        return f"COUNT(DISTINCT {col})"
    return f"{agg_fn}({col})"


def _agg_alias(agg_fn: str, measure: str) -> str:
    """Render the aggregate column alias."""
    prefix = _AGG_PREFIX.get(agg_fn, agg_fn.lower())
    return f"{prefix}_{measure}"


def generate_lod_sql(parsed: LodParseResult, parent_view: str) -> str:
    """Generate derived-table SQL for a parsed FIXED LOD.

    Produces::

        SELECT dim1, dim2, AGG(measure) AS alias
        FROM ${parent_view.SQL_TABLE_NAME}
        GROUP BY 1, 2

    Args:
        parsed: Structured result from ``parse_simple_fixed_lod()``.
        parent_view: Normalized name of the parent LookML view.

    Returns:
        A SQL string suitable for use in a LookML ``derived_table`` block.
    """
    alias = _agg_alias(parsed.aggregate_fn, parsed.measure)
    agg_expr = _agg_sql(parsed.aggregate_fn, parsed.measure)

    select_cols = ", ".join(parsed.dimensions)
    group_by = ", ".join(str(i + 1) for i in range(len(parsed.dimensions)))

    return (
        f"SELECT {select_cols}, {agg_expr} AS {alias} "
        f"FROM ${{{parent_view}.SQL_TABLE_NAME}} "
        f"GROUP BY {group_by}"
    )


def generate_lod_view_name(parent_view: str, parsed: LodParseResult) -> str:
    """Generate a descriptive snake_case view name for the derived table.

    Pattern: ``{parent}_{dims...}_{agg_prefix}_{measure}``

    Args:
        parent_view: Normalized name of the parent LookML view.
        parsed: Structured result from ``parse_simple_fixed_lod()``.

    Returns:
        A snake_case view name string.
    """
    alias = _agg_alias(parsed.aggregate_fn, parsed.measure)
    dims = "_".join(parsed.dimensions)
    return f"{parent_view}_{dims}_{alias}"
