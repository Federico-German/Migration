"""Normalization: converts a WorkbookInventory into a NormalizedWorkbook."""
from __future__ import annotations

import hashlib
import re
from typing import List

from tableau_migrate.inventory.models import WorkbookInventory
from typing import Literal
from tableau_migrate.semantic.models import (
    NormalizedDashboard,
    NormalizedDatasource,
    NormalizedField,
    NormalizedHierarchy,
    NormalizedSemanticLayer,
    NormalizedWorksheet,
)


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

    normalized_datasources = _normalize_datasources(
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
        warnings=warnings,
    )


def _normalize_datasources(
    inventory: WorkbookInventory,
    workbook_id: str,
    warnings: List[str],
) -> List[NormalizedDatasource]:
    ds_raw_names = [ds.name for ds in inventory.datasources]
    ds_norm_names = resolve_collisions(ds_raw_names)

    result = []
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

        result.append(
            NormalizedDatasource(
                id=ds_id,
                name=ds_norm,
                label=label,
                connection_class=ds.connection_class,
                dbname=ds.dbname,
                server=ds.server,
                db_schema=ds.db_schema,
                table_name=ds.table_name,
                fields=norm_fields,
                hierarchies=norm_hierarchies,
            )
        )

    return result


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
