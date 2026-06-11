"""Workbook inventory extractor: converts a TableauDocument into a WorkbookInventory."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List
from xml.etree.ElementTree import Element

import copy
import xml.etree.ElementTree as _ET

from tableau_migrate.ingestion.errors import TableauParseError
from tableau_migrate.tableau_parser.document import TableauDocument
from tableau_migrate.inventory.models import (
    CalculatedFieldInventory,
    DashboardInventory,
    DatasourceInventory,
    DrillPathInventory,
    FieldRef,
    JoinInventory,
    ParameterInventory,
    WorkbookInventory,
    WorksheetInventory,
)


def extract_inventory(doc: TableauDocument) -> WorkbookInventory:
    """Extract a normalized inventory from a parsed Tableau document.

    Args:
        doc: A TableauDocument produced by the ingestion stage.

    Returns:
        A WorkbookInventory capturing dashboards, worksheets, data sources,
        calculated fields, usage edges, and any warnings for missing metadata.
    """
    root = doc.root
    warnings: List[str] = []

    datasources = _extract_datasources(root, warnings)
    worksheets = _extract_worksheets(root, warnings)
    _backfill_fields_from_worksheets(datasources, worksheets, warnings)
    dashboards = _extract_dashboards(root, worksheets, warnings)

    workbook_name = root.get("caption") or Path(doc.source_path).stem

    return WorkbookInventory(
        workbook_name=workbook_name,
        dashboards=dashboards,
        worksheets=worksheets,
        datasources=datasources,
        warnings=warnings,
    )


def _extract_datasources(
    root: Element, warnings: List[str]
) -> List[DatasourceInventory]:
    """Extract all data sources from the workbook root element."""
    result = []
    ds_container = root.find("datasources")
    if ds_container is None:
        warnings.append("No <datasources> element found in workbook.")
        return result

    for ds_el in ds_container.findall("datasource"):
        name = ds_el.get("name") or ""
        caption = ds_el.get("caption")

        conn_el = ds_el.find("connection")
        connection_class = None
        dbname = None
        server = None
        db_schema = None
        table_name = None
        custom_sql = None
        if conn_el is not None:
            connection_class = conn_el.get("class")
            dbname = conn_el.get("dbname")
            server = conn_el.get("server")
            db_schema, table_name = _extract_relation_metadata(
                conn_el, name, warnings
            )
            if table_name is None:
                text_rels = [
                    r for r in conn_el.findall("relation")
                    if r.get("type") == "text"
                ]
                if text_rels and text_rels[0].text:
                    custom_sql = text_rels[0].text.strip()
        else:
            warnings.append(
                f"Data source {name!r} has no <connection> element."
            )

        joins: List[JoinInventory] = []
        cols_map: Dict[str, str] = {}
        if conn_el is not None:
            root_rel = conn_el.find("relation")
            if root_rel is not None and root_rel.get("type") == "join":
                joins = _extract_joins(root_rel)
            cols_map = _extract_cols_map(ds_el)

        fields: List[FieldRef] = []
        calculated_fields: List[CalculatedFieldInventory] = []
        parameters: List[ParameterInventory] = []
        drill_paths: List[DrillPathInventory] = []

        for col_el in ds_el.findall("column"):
            col_name = col_el.get("name") or ""
            datatype = col_el.get("datatype")
            role = col_el.get("role")
            aggregation = col_el.get("aggregation")

            param_domain_type = col_el.get("param-domain-type")
            if param_domain_type is not None:
                parameters.append(
                    ParameterInventory(
                        name=col_name,
                        caption=col_el.get("caption"),
                        datatype=datatype,
                        domain_type=param_domain_type,
                        default_value=col_el.get("value"),
                    )
                )
                continue

            calc_el = col_el.find("calculation")
            if calc_el is not None:
                formula = calc_el.get("formula") or ""
                referenced = _extract_field_references(formula)
                calc_class = calc_el.get("class")
                bin_size_raw = calc_el.get("size")
                bin_peg_raw = calc_el.get("peg")
                calculated_fields.append(
                    CalculatedFieldInventory(
                        name=col_name,
                        caption=col_el.get("caption"),
                        datatype=datatype,
                        role=role,
                        formula=formula,
                        referenced_fields=referenced,
                        aggregation=aggregation,
                        calculation_class=calc_class,
                        bin_size=(
                            float(bin_size_raw)
                            if bin_size_raw is not None else None
                        ),
                        bin_size_parameter=calc_el.get("size-parameter"),
                        bin_peg=(
                            float(bin_peg_raw)
                            if bin_peg_raw is not None else None
                        ),
                    )
                )
            else:
                fields.append(
                    FieldRef(
                        name=col_name,
                        datatype=datatype,
                        role=role,
                        aggregation=aggregation,
                    )
                )

        for dp_container in ds_el.findall("drill-paths"):
            for dp_el in dp_container.findall("drill-path"):
                dp_name = dp_el.get("name") or ""
                dp_fields = [
                    f.text or "" for f in dp_el.findall("field")
                ]
                drill_paths.append(DrillPathInventory(
                    name=dp_name, fields=dp_fields))

        result.append(
            DatasourceInventory(
                name=name,
                caption=caption,
                connection_class=connection_class,
                dbname=dbname,
                server=server,
                db_schema=db_schema,
                table_name=table_name,
                custom_sql=custom_sql,
                fields=fields,
                calculated_fields=calculated_fields,
                parameters=parameters,
                drill_paths=drill_paths,
                joins=joins,
                cols_map=cols_map,
            )
        )

    return result


def _extract_worksheets(
    root: Element, warnings: List[str]
) -> List[WorksheetInventory]:
    """Extract all worksheets from the workbook root element."""
    result = []
    ws_container = root.find("worksheets")
    if ws_container is None:
        warnings.append("No <worksheets> element found in workbook.")
        return result

    for ws_el in ws_container.findall("worksheet"):
        ws_name = ws_el.get("name") or ""

        fields_by_datasource: Dict[str, List[FieldRef]] = {}
        datasource_name: str | None = None

        view_el = ws_el.find(".//view")
        if view_el is not None:
            ds_dep_els = view_el.findall("datasource-dependencies")
            for dep_el in ds_dep_els:
                dep_ds_name = dep_el.get("datasource") or ""
                if datasource_name is None:
                    datasource_name = dep_ds_name

                # Build a derivation map from <column-instance> elements:
                # column-instance has column='[Age]' derivation='Avg'
                col_instance_derivation: Dict[str, str] = {}
                for ci_el in dep_el.findall("column-instance"):
                    col_ref = ci_el.get("column") or ""
                    deriv = ci_el.get("derivation")
                    if col_ref and deriv and deriv.lower() != "none":
                        col_instance_derivation[col_ref] = deriv

                dep_fields: List[FieldRef] = []
                for col_el in dep_el.findall("column"):
                    col_name = col_el.get("name") or ""
                    # <column derivation=...> takes precedence; fall back to
                    # <column-instance> derivation for the same column name
                    derivation = (
                        col_el.get("derivation")
                        or col_instance_derivation.get(col_name)
                    )
                    dep_fields.append(
                        FieldRef(
                            name=col_name,
                            datatype=col_el.get("datatype"),
                            role=col_el.get("role"),
                            derivation=derivation,
                        )
                    )
                if dep_ds_name:
                    fields_by_datasource[dep_ds_name] = dep_fields

        # Build flat list for analytics feature detection
        all_fields: List[FieldRef] = [
            f for fs in fields_by_datasource.values() for f in fs
        ]
        analytics_features = _detect_analytics_features(
            ws_el, all_fields
        )

        mark_el = ws_el.find(".//mark")
        mark_type: str | None = None
        if mark_el is not None:
            mark_type = mark_el.get("class") or None

        result.append(
            WorksheetInventory(
                name=ws_name,
                datasource_name=datasource_name,
                mark_type=mark_type,
                fields_by_datasource=fields_by_datasource,
                analytics_features=analytics_features,
            )
        )

    return result


_ADHOC_CLUSTER_RE = re.compile(r"AdhocCluster:\d+", re.IGNORECASE)


def _detect_analytics_features(
    ws_el: Element, used_fields: List[FieldRef]
) -> List[str]:
    """Detect Tableau built-in analytics features in a worksheet.

    Checks for:
    - ``<forecast>`` elements (Tableau forecasting)
    - ``<trend-line>`` elements (Tableau trend lines)
    - ``AdhocCluster:*`` field names (Tableau clustering)
    """
    features: List[str] = []

    _FORECAST_TAGS = (
        ".//forecast-specification",
        ".//forecast",
    )
    if any(ws_el.find(t) is not None for t in _FORECAST_TAGS):
        features.append("forecast")

    _TREND_TAGS = (
        ".//trend-line",
        ".//reference-line",
    )
    if any(ws_el.find(t) is not None for t in _TREND_TAGS):
        features.append("trend_line")

    for f in used_fields:
        if _ADHOC_CLUSTER_RE.search(f.name):
            features.append("clustering")
            break

    return features


def _extract_dashboards(
    root: Element,
    worksheets: List[WorksheetInventory],
    warnings: List[str],
) -> List[DashboardInventory]:
    """Extract all dashboards from the workbook root element."""
    ws_by_name = {ws.name: ws for ws in worksheets}

    result = []
    db_container = root.find("dashboards")
    if db_container is None:
        warnings.append("No <dashboards> element found in workbook.")
        return result

    for db_el in db_container.findall("dashboard"):
        db_name = db_el.get("name") or ""

        worksheet_refs: List[WorksheetInventory] = []
        for zone_el in db_el.iter("zone"):
            zone_name = zone_el.get("name") or ""
            # Dual-format predicate:
            #   Legacy (pre-2020): <zone type='worksheet' name='...' />
            #   Modern (Tableau Desktop 2020+): worksheet zones have a name
            #   matching a known worksheet and NO type-v2 attribute; all
            #   non-worksheet zones (filters, text, titles, legends) carry type-v2.
            is_legacy = zone_el.get("type") == "worksheet"
            is_modern = zone_name in ws_by_name and zone_el.get(
                "type-v2") is None
            if is_legacy or is_modern:
                if zone_name in ws_by_name:
                    if ws_by_name[zone_name] not in worksheet_refs:
                        worksheet_refs.append(ws_by_name[zone_name])
                else:
                    warnings.append(
                        f"Dashboard {db_name!r} references unknown "
                        f"worksheet {zone_name!r}."
                    )

        result.append(
            DashboardInventory(name=db_name, worksheets=worksheet_refs)
        )

    return result


def _backfill_fields_from_worksheets(
    datasources: List[DatasourceInventory],
    worksheets: List[WorksheetInventory],
    warnings: List[str],
) -> None:
    """Backfill datasource fields from worksheet usage.

    Federated or live datasources may not declare all fields as <column>
    elements.  Worksheets reference additional fields via
    <datasource-dependencies>.  This function adds any worksheet-used
    fields that are missing from the datasource's field list.

    Uses per-datasource provenance from ``fields_by_datasource`` so
    that fields are backfilled only to their owning datasource.
    Also enriches existing fields with ``aggregation`` from worksheet
    ``derivation`` when the field's aggregation is currently ``None``.

    Mutates ``datasources`` in-place (replaces entries).
    """
    ds_by_name = {ds.name: (i, ds) for i, ds in enumerate(datasources)}

    for ws in worksheets:
        # Iterate per-datasource field provenance map
        for dep_ds_name, dep_fields in ws.fields_by_datasource.items():
            if dep_ds_name not in ds_by_name:
                continue
            idx, ds = ds_by_name[dep_ds_name]
            existing_names = {f.name for f in ds.fields}
            # Also exclude calculated fields and parameters
            existing_names |= {c.name for c in ds.calculated_fields}
            existing_names |= {p.name for p in ds.parameters}

            new_fields: List[FieldRef] = []
            updated_fields: List[FieldRef] = list(ds.fields)

            for wf in dep_fields:
                if wf.name not in existing_names:
                    existing_names.add(wf.name)
                    # Backfill without derivation (use as plain FieldRef)
                    new_fields.append(FieldRef(
                        name=wf.name,
                        datatype=wf.datatype,
                        role=wf.role,
                    ))
                else:
                    # Enrich existing field aggregation from derivation
                    # when aggregation is currently None
                    if wf.derivation is not None:
                        updated_fields = [
                            (
                                f.model_copy(
                                    update={"aggregation": wf.derivation}
                                )
                                if f.name == wf.name
                                and f.aggregation is None
                                else f
                            )
                            for f in updated_fields
                        ]

            if new_fields:
                added_names = ", ".join(
                    f.name.strip("[]") for f in new_fields
                )
                warnings.append(
                    f"Data source {ds.name!r}: backfilled "
                    f"{len(new_fields)} field(s) from worksheet "
                    f"usage ({added_names})."
                )

            if new_fields or updated_fields != list(ds.fields):
                replaced = ds.model_copy(
                    update={"fields": updated_fields + new_fields}
                )
                datasources[idx] = replaced
                ds_by_name[dep_ds_name] = (idx, replaced)


def _extract_relation_metadata(
    conn_el: Element,
    ds_name: str,
    warnings: List[str],
) -> tuple[str | None, str | None]:
    """Extract schema and table_name from a <relation type='table'> element.

    Returns:
        (schema, table_name) — both None when no table relation is found.
    """
    relation_els = conn_el.findall("relation")
    if not relation_els:
        return None, None

    text_relations = [
        r for r in relation_els if r.get("type") == "text"
    ]
    table_relations = [
        r for r in relation_els if r.get("type") == "table"
    ]

    if not table_relations:
        if text_relations:
            warnings.append(
                f"Data source {ds_name!r} uses a custom SQL relation; "
                "sql_table_name extraction skipped."
            )
        return None, None

    rel_el = table_relations[0]
    raw_table = rel_el.get("table") or ""
    raw_table = raw_table.replace("[", "").replace("]", "")

    if "." in raw_table:
        parts = raw_table.split(".", 1)
        return parts[0], parts[1]
    return None, raw_table or None


def _extract_joins(root_rel: Element) -> List[JoinInventory]:
    """Recursively flatten a Tableau join tree into JoinInventory entries.

    Each join node in the tree produces one JoinInventory.  The
    ``left_table`` for a join is the deepest left-most
    ``<relation type='table'>`` leaf; the ``right_table`` is the direct
    ``<relation type='table'>`` child on the right side.

    Args:
        root_rel: The root ``<relation>`` element (may be join or table).

    Returns:
        Flat list of JoinInventory objects, outermost join first.
    """
    result: List[JoinInventory] = []
    _flatten_join(root_rel, result)
    return result


def _flatten_join(
    rel: Element, result: List[JoinInventory]
) -> None:
    """Recursive helper for _extract_joins."""
    if rel.get("type") != "join":
        return

    rel_children = [c for c in rel if c.tag == "relation"]
    if len(rel_children) < 2:
        return

    left_child = rel_children[0]
    right_child = rel_children[-1]

    left_table = _deepest_left_table(left_child)
    right_table = right_child.get("name") or right_child.get("table", "")
    if not right_table:
        right_table = _deepest_left_table(right_child) or ""

    join_type = rel.get("join") or "inner"

    clause = rel.find("clause")
    ops: List[str] = []
    if clause is not None:
        for expr in clause.findall(".//expression"):
            op = expr.get("op", "")
            if op and op != "=":
                ops.append(op)
    on_clause = " = ".join(ops) if ops else ""

    result.append(JoinInventory(
        left_table=left_table or "",
        right_table=right_table,
        join_type=join_type,
        on_clause=on_clause,
    ))

    if left_child.get("type") == "join":
        _flatten_join(left_child, result)


def _deepest_left_table(rel: Element) -> str:
    """Return the name of the deepest left-most table leaf in a relation tree."""
    if rel.get("type") == "table":
        return rel.get("name") or rel.get("table", "")
    children = [c for c in rel if c.tag == "relation"]
    if children:
        return _deepest_left_table(children[0])
    return ""


def _extract_cols_map(ds_el: Element) -> Dict[str, str]:
    """Extract the <cols> map from a datasource element.

    Returns a dict mapping display column name (bracket-stripped) to
    the owning table name extracted from the value ``[Table].[Field]``.

    Args:
        ds_el: The ``<datasource>`` element.

    Returns:
        Dict ``{display_name: table_name}`` or empty dict.
    """
    result: Dict[str, str] = {}
    cols_el = ds_el.find("cols")
    if cols_el is None:
        conn_el = ds_el.find("connection")
        if conn_el is not None:
            cols_el = conn_el.find("cols")
    if cols_el is None:
        return result
    for map_el in cols_el.findall("map"):
        key = map_el.get("key", "")
        value = map_el.get("value", "")
        stripped_key = key.strip("[]")
        if not stripped_key or not value:
            continue
        table_part = value.strip("[]").split("].[")
        if table_part:
            result[stripped_key] = table_part[0].strip("[]")
    return result


_FIELD_REF_RE = re.compile(r"\[([^\[\]]+)\]")


def _extract_field_references(formula: str) -> List[str]:
    """Extract Tableau field references of the form [FieldName] from a formula."""
    return list(dict.fromkeys(f"[{m}]" for m in _FIELD_REF_RE.findall(formula)))


def extract_datasource_file(doc: TableauDocument) -> DatasourceInventory:
    """Extract a DatasourceInventory from a standalone TDS TableauDocument.

    A TDS file has a ``<datasource>`` root element (not ``<workbook>``).
    This function wraps the root in a synthetic ``<datasources>`` container
    and delegates to the existing :func:`_extract_datasources` logic.

    Args:
        doc: A TableauDocument whose root element is ``<datasource>``.

    Returns:
        A DatasourceInventory extracted from the TDS root.

    Raises:
        TableauParseError: If the root element is not ``<datasource>``.
    """
    root = doc.root
    if root.tag != "datasource":
        raise TableauParseError(
            f"Expected <datasource> root element in TDS file "
            f"{doc.source_path!r}, got <{root.tag}>."
        )

    # _extract_datasources expects a workbook-like root with a <datasources>
    # child. Build a synthetic wrapper so we can reuse the existing logic.
    container = _ET.Element("datasources")
    container.append(copy.deepcopy(root))
    workbook_wrapper = _ET.Element("workbook")
    workbook_wrapper.append(container)

    warnings: List[str] = []
    datasources = _extract_datasources(workbook_wrapper, warnings)

    if not datasources:
        raise TableauParseError(
            f"No datasource could be extracted from TDS file "
            f"{doc.source_path!r}."
        )

    return datasources[0]
