"""Normalization: converts a WorkbookInventory into a NormalizedWorkbook."""
from __future__ import annotations

import hashlib
import re
from typing import Dict, List, Literal, Tuple

from tableau_migrate.inventory.models import JoinInventory, WorkbookInventory
from tableau_migrate.semantic.models import (
    NormalizedDashboard,
    NormalizedDatasource,
    NormalizedField,
    NormalizedHierarchy,
    NormalizedJoinRelationship,
    NormalizedSemanticLayer,
    NormalizedWorksheet,
)


_TABLEAU_REF_RE = re.compile(
    r"\[(?P<tbl>[^\]]+)\]\.\[(?P<col>[^\]]+)\]"
)

_JOIN_TYPE_MAP: Dict[str, str] = {
    "inner": "many_to_one",
    "left": "many_to_one",
    "right": "many_to_one",
    "full": "full_outer",
    "cross": "many_to_many",
}


# Tableau clustering generates fields named AdhocCluster:N.
# These are categorical labels (1, 2, 3…), not quantities.
_ADHOC_CLUSTER_RE = re.compile(r"AdhocCluster:\d+", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Public helpers (tested directly by 5.2 and 5.4)
# ---------------------------------------------------------------------------

def normalize_identifier(name: str) -> str:
    """Convert a Tableau display name to a valid snake_case ASCII identifier.

    Rules:
    - Strip leading/trailing whitespace.
    - Lowercase.
    - Replace non-alphanumeric sequences (including spaces) with underscores.
    - Remove leading/trailing underscores.
    - Collapse consecutive underscores.
    - Ensure result starts with a letter; prepend 'field_' if it starts with
      a digit.

    Args:
        name: Original Tableau display name (may include spaces, brackets, etc.)

    Returns:
        A valid snake_case identifier matching [a-z][a-z0-9_]*.
    """
    s = name.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    s = s.strip("_")
    s = re.sub(r"_+", "_", s)
    if not s:
        s = "unknown"
    if s[0].isdigit():
        s = "field_" + s
    return s


def resolve_collisions(names: List[str]) -> List[str]:
    """Resolve a list of raw names to unique snake_case identifiers.

    The first occurrence keeps the base identifier; subsequent collisions get
    deterministic _2, _3, ... suffixes by ordinal position in the source list.

    Args:
        names: Ordered list of raw display names in their source order.

    Returns:
        A list of resolved snake_case identifiers in the same order.
    """
    seen: dict[str, int] = {}
    result = []
    for name in names:
        base = normalize_identifier(name)
        if base not in seen:
            seen[base] = 1
            result.append(base)
        else:
            seen[base] += 1
            result.append(f"{base}_{seen[base]}")
    return result


def generate_id(object_type: str, normalized_name: str, parent_id: str = "") -> str:
    """Generate a deterministic stable ID for a semantic object.

    ID format: ``<object_type>_<16-hex-char SHA-256 prefix>``

    The hash input is ``object_type:normalized_name:parent_id``.

    Args:
        object_type: Human-readable type prefix (e.g. "workbook", "field").
        normalized_name: The normalized identifier for the object.
        parent_id: Optional stable ID of the parent scope.

    Returns:
        A stable ID string of the form ``<type>_<16hex>``.
    """
    raw = f"{object_type}:{normalized_name}:{parent_id}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return f"{object_type}_{digest}"


# ---------------------------------------------------------------------------
# Main normalization entry point
# ---------------------------------------------------------------------------

def normalize_inventory(
    inventory: WorkbookInventory,
    source_type: Literal["workbook", "datasource", "combined"] = "workbook",
) -> NormalizedSemanticLayer:
    """Convert a WorkbookInventory into a NormalizedSemanticLayer.

    Args:
        inventory: Raw inventory produced by the extraction stage.
        source_type: Provenance of the input ("workbook", "datasource",
            or "combined"). Defaults to "workbook".

    Returns:
        A NormalizedSemanticLayer with stable IDs, snake_case identifiers,
        and original labels preserved.
    """
    warnings = list(inventory.warnings)

    workbook_raw_name = inventory.workbook_name or "workbook"
    workbook_norm = normalize_identifier(workbook_raw_name)
    workbook_id = generate_id("workbook", workbook_norm)

    normalized_datasources, join_relationships = _normalize_datasources(
        inventory, workbook_id, warnings
    )
    normalized_worksheets = _normalize_worksheets(
        inventory, workbook_id, warnings
    )
    normalized_dashboards = _normalize_dashboards(
        inventory, workbook_id, warnings
    )

    return NormalizedSemanticLayer(
        id=workbook_id,
        name=workbook_norm,
        label=workbook_raw_name,
        source_type=source_type,
        dashboards=normalized_dashboards,
        worksheets=normalized_worksheets,
        datasources=normalized_datasources,
        join_relationships=join_relationships,
        warnings=warnings,
    )


def _collect_table_names(joins: List[JoinInventory]) -> List[str]:
    """Return unique table names from a join list, primary (left-most) first.

    Args:
        joins: List of JoinInventory objects.

    Returns:
        Ordered list of unique table names (primary table first).
    """
    if not joins:
        return []
    seen: List[str] = []
    # Primary is the left_table of the last (innermost / flat) join
    primary = joins[-1].left_table
    if primary and primary not in seen:
        seen.append(primary)
    for j in joins:
        if j.left_table and j.left_table not in seen:
            seen.append(j.left_table)
        if j.right_table and j.right_table not in seen:
            seen.append(j.right_table)
    return seen


def _resolve_field_owner(
    field_name: str,
    field_label: str,
    cols_map: Dict[str, str],
    table_names: List[str],
    primary_table: str,
    warnings: List[str],
) -> str:
    """Resolve which physical table owns a field using three-tier priority.

    Priority:
    1. cols_map — display label maps directly to a table name.
    2. Bracket-qualified name — ``[Table].[Field]`` pattern.
    3. Fallback to primary table (with warning).

    Args:
        field_name: Original Tableau bracket field name (e.g. ``[Account].[Fax]``).
        field_label: Display label (bracket-stripped).
        cols_map: Dict mapping display name → table name.
        table_names: All known table names in the join.
        primary_table: Fallback table name.
        warnings: Mutable list; warning appended on fallback.

    Returns:
        The owning table name string.
    """
    # Tier 1: cols_map
    if field_label in cols_map:
        return cols_map[field_label]

    # Tier 2: bracket-qualified name [Table].[Field]
    m = _TABLEAU_REF_RE.match(field_name.strip())
    if m:
        tbl = m.group("tbl")
        if tbl in table_names:
            return tbl

    # Tier 3: fallback
    warnings.append(
        f"Field {field_label!r} is unresolvable to a specific table; "
        f"fallback to primary table {primary_table!r}."
    )
    return primary_table


def _transform_on_clause(
    on_clause: str,
    table_to_view: Dict[str, str],
) -> str:
    """Transform Tableau ``[Table].[Field]`` ON clause to LookML ``${view.field}``.

    Non-Tableau clauses (no bracket notation) are returned unchanged.

    Args:
        on_clause: Raw ON clause string from JoinInventory.
        table_to_view: Mapping of Tableau table alias → normalized view name.

    Returns:
        Transformed ON clause string.
    """
    def _replace(m: re.Match) -> str:
        tbl = m.group("tbl")
        col = m.group("col")
        view = table_to_view.get(tbl)
        if view is None:
            return m.group(0)
        field_norm = normalize_identifier(col)
        return f"${{{view}.{field_norm}}}"

    return _TABLEAU_REF_RE.sub(_replace, on_clause)


def _split_by_joins(
    ds: NormalizedDatasource,
    joins: List[JoinInventory],
    cols_map: Dict[str, str],
    workbook_id: str,
) -> Tuple[List[NormalizedDatasource], List[NormalizedJoinRelationship], List[str]]:
    """Split a joined NormalizedDatasource into per-table NormalizedDatasource objects.

    Args:
        ds: The original NormalizedDatasource (fields are all unassigned).
        joins: Join metadata from extraction.
        cols_map: Column display name → table name ownership map.
        workbook_id: Parent workbook ID for stable ID generation.

    Returns:
        Tuple of (list of split NormalizedDatasource, list of NormalizedJoinRelationship, warnings).
    """
    warnings: List[str] = []
    if not joins:
        return [ds], [], warnings

    table_names = _collect_table_names(joins)
    primary_table = table_names[0] if table_names else (ds.label or ds.name)

    # Normalize table alias names → view names (collision-safe)
    view_names = resolve_collisions(table_names)
    table_to_view: Dict[str, str] = dict(zip(table_names, view_names))

    # Build per-table field buckets
    buckets: Dict[str, List[NormalizedField]] = {
        t: [] for t in table_names
    }
    for field in ds.fields:
        label = field.label
        orig_name = field.original_tableau_name or field.name
        owner = _resolve_field_owner(
            field_name=orig_name,
            field_label=label,
            cols_map=cols_map,
            table_names=table_names,
            primary_table=primary_table,
            warnings=warnings,
        )
        if owner not in buckets:
            owner = primary_table
        buckets[owner].append(field)

    # Build NormalizedDatasource per table
    result_ds: List[NormalizedDatasource] = []
    for table_name in table_names:
        view_name = table_to_view[table_name]
        ds_id = generate_id("datasource", view_name, parent_id=workbook_id)
        result_ds.append(
            NormalizedDatasource(
                id=ds_id,
                name=view_name,
                label=table_name,
                connection_class=ds.connection_class,
                dbname=ds.dbname,
                server=ds.server,
                db_schema=ds.db_schema,
                table_name=ds.table_name,
                source_table=table_name,
                fields=buckets[table_name],
                hierarchies=ds.hierarchies,
            )
        )

    # Build NormalizedJoinRelationship list
    result_rels: List[NormalizedJoinRelationship] = []
    for j in joins:
        left_view = table_to_view.get(
            j.left_table, normalize_identifier(j.left_table))
        right_view = table_to_view.get(
            j.right_table, normalize_identifier(j.right_table))
        sql_on = _transform_on_clause(j.on_clause, table_to_view)
        rel_type = _JOIN_TYPE_MAP.get(j.join_type.lower(), "many_to_one")
        result_rels.append(NormalizedJoinRelationship(
            left_view=left_view,
            right_view=right_view,
            join_type=j.join_type,
            relationship=rel_type,
            sql_on=sql_on,
        ))

    return result_ds, result_rels, warnings


def _normalize_datasources(
    inventory: WorkbookInventory,
    workbook_id: str,
    warnings: List[str],
) -> Tuple[List[NormalizedDatasource], List[NormalizedJoinRelationship]]:
    ds_raw_names = [ds.name for ds in inventory.datasources]
    ds_norm_names = resolve_collisions(ds_raw_names)

    result: List[NormalizedDatasource] = []
    all_join_relationships: List[NormalizedJoinRelationship] = []

    for ds, ds_norm in zip(inventory.datasources, ds_norm_names):
        label = ds.caption or ds.name
        if not ds.caption:
            warnings.append(
                f"Data source {ds.name!r} has no caption; using name as label."
            )
        ds_id = generate_id("datasource", ds_norm, parent_id=workbook_id)

        # Combine regular fields, calculated fields, and parameters for
        # collision resolution. Parameters: prefer caption over bracket name.
        all_field_names = (
            [f.name for f in ds.fields]
            + [c.caption or c.name for c in ds.calculated_fields]
            + [p.caption or _strip_brackets(p.name) for p in ds.parameters]
        )
        all_field_norm = resolve_collisions(all_field_names)

        reg_count = len(ds.fields)
        calc_count = len(ds.calculated_fields)
        norm_fields: List[NormalizedField] = []

        for raw_f, norm_n in zip(ds.fields, all_field_norm[:reg_count]):
            field_label = _strip_brackets(raw_f.name)
            field_id = generate_id("field", norm_n, parent_id=ds_id)
            datatype = raw_f.datatype
            if _ADHOC_CLUSTER_RE.search(raw_f.name):
                datatype = "string"
            norm_fields.append(
                NormalizedField(
                    id=field_id,
                    name=norm_n,
                    label=field_label,
                    datatype=datatype,
                    role=raw_f.role,
                    aggregation=raw_f.aggregation,
                )
            )

        for raw_c, norm_n in zip(
            ds.calculated_fields,
            all_field_norm[reg_count:reg_count + calc_count],
        ):
            field_label = raw_c.caption or _strip_brackets(raw_c.name)
            field_id = generate_id("field", norm_n, parent_id=ds_id)
            norm_fields.append(
                NormalizedField(
                    id=field_id,
                    name=norm_n,
                    label=field_label,
                    datatype=raw_c.datatype,
                    role=raw_c.role,
                    formula=raw_c.formula,
                    referenced_fields=raw_c.referenced_fields,
                    aggregation=raw_c.aggregation,
                    calculation_class=raw_c.calculation_class,
                    bin_size=raw_c.bin_size,
                    bin_size_parameter=raw_c.bin_size_parameter,
                    bin_peg=raw_c.bin_peg,
                )
            )

        for raw_p, norm_n in zip(
            ds.parameters,
            all_field_norm[reg_count + calc_count:],
        ):
            assert raw_p.name, (
                f"Parameter in datasource {ds.name!r} has no name "
                "(original Tableau bracket name). "
                "original_tableau_name cannot be set without it."
            )
            param_label = raw_p.caption or _strip_brackets(raw_p.name)
            field_id = generate_id("field", norm_n, parent_id=ds_id)
            param_range = None
            if raw_p.range_min is not None or raw_p.range_max is not None:
                param_range = {
                    "min": raw_p.range_min,
                    "max": raw_p.range_max,
                }
            norm_fields.append(
                NormalizedField(
                    id=field_id,
                    name=norm_n,
                    label=param_label,
                    datatype=raw_p.datatype,
                    is_parameter=True,
                    param_domain_type=raw_p.domain_type,
                    param_default_value=raw_p.default_value,
                    param_allowed_values=(
                        list(raw_p.allowed_values)
                        if raw_p.allowed_values else None
                    ),
                    param_range=param_range,
                    original_tableau_name=raw_p.name,
                )
            )

        # Build set of known normalized field names for unknown-field detection
        known_field_labels = {
            _strip_brackets(f.name) for f in ds.fields
        } | {
            c.caption or _strip_brackets(c.name) for c in ds.calculated_fields
        }

        norm_hierarchies: List[NormalizedHierarchy] = []
        for dp in ds.drill_paths:
            hier_name = normalize_identifier(dp.name)
            norm_field_names: List[str] = []
            for raw_field in dp.fields:
                stripped = _strip_brackets(raw_field)
                norm_fn = normalize_identifier(stripped)
                norm_field_names.append(norm_fn)
                if stripped not in known_field_labels:
                    warnings.append(
                        f"Drill-path {dp.name!r} in datasource {ds.name!r} "
                        f"references field {stripped!r} not found in datasource columns."
                    )
            norm_hierarchies.append(
                NormalizedHierarchy(
                    name=hier_name,
                    label=dp.name,
                    field_names=norm_field_names,
                )
            )

        norm_ds = NormalizedDatasource(
            id=ds_id,
            name=ds_norm,
            label=label,
            connection_class=ds.connection_class,
            dbname=ds.dbname,
            server=ds.server,
            db_schema=ds.db_schema,
            table_name=ds.table_name,
            custom_sql=ds.custom_sql,
            fields=norm_fields,
            hierarchies=norm_hierarchies,
        )

        if ds.joins:
            split_ds, split_rels, split_warnings = _split_by_joins(
                norm_ds, list(ds.joins), dict(ds.cols_map), workbook_id
            )
            result.extend(split_ds)
            all_join_relationships.extend(split_rels)
            warnings.extend(split_warnings)
        else:
            result.append(norm_ds)

    return result, all_join_relationships


def _normalize_worksheets(
    inventory: WorkbookInventory,
    workbook_id: str,
    warnings: List[str],
) -> List[NormalizedWorksheet]:
    ws_raw_names = [ws.name for ws in inventory.worksheets]
    ws_norm_names = resolve_collisions(ws_raw_names)

    result = []
    for ws, ws_norm in zip(inventory.worksheets, ws_norm_names):
        ws_id = generate_id("worksheet", ws_norm, parent_id=workbook_id)
        used_field_names = [f.name for f in ws.used_fields]
        result.append(
            NormalizedWorksheet(
                id=ws_id,
                name=ws_norm,
                label=ws.name,
                datasource_name=ws.datasource_name,
                mark_type=ws.mark_type,
                used_field_names=used_field_names,
            )
        )

    return result


def _normalize_dashboards(
    inventory: WorkbookInventory,
    workbook_id: str,
    warnings: List[str],
) -> List[NormalizedDashboard]:
    db_raw_names = [db.name for db in inventory.dashboards]
    db_norm_names = resolve_collisions(db_raw_names)

    result = []
    for db, db_norm in zip(inventory.dashboards, db_norm_names):
        db_id = generate_id("dashboard", db_norm, parent_id=workbook_id)
        worksheet_names = [ws.name for ws in db.worksheets]
        result.append(
            NormalizedDashboard(
                id=db_id,
                name=db_norm,
                label=db.name,
                worksheet_names=worksheet_names,
            )
        )

    return result


def _strip_brackets(name: str) -> str:
    """Remove surrounding Tableau bracket notation, e.g. '[Sales]' → 'Sales'."""
    if name.startswith("[") and name.endswith("]"):
        return name[1:-1]
    return name
