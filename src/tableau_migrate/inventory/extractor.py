"""Workbook inventory extractor: converts a TableauDocument into a WorkbookInventory."""
from __future__ import annotations

import re
from pathlib import Path
from typing import List
from xml.etree.ElementTree import Element

from tableau_migrate.tableau_parser.document import TableauDocument
from tableau_migrate.inventory.models import (
    CalculatedFieldInventory,
    DashboardInventory,
    DatasourceInventory,
    DrillPathInventory,
    FieldRef,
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
        if conn_el is not None:
            connection_class = conn_el.get("class")
            dbname = conn_el.get("dbname")
            server = conn_el.get("server")
            db_schema, table_name = _extract_relation_metadata(
                conn_el, name, warnings
            )
        else:
            warnings.append(
                f"Data source {name!r} has no <connection> element."
            )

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
                calculated_fields.append(
                    CalculatedFieldInventory(
                        name=col_name,
                        caption=col_el.get("caption"),
                        datatype=datatype,
                        role=role,
                        formula=formula,
                        referenced_fields=referenced,
                        aggregation=aggregation,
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

        dp_container = ds_el.find("drill-paths")
        if dp_container is not None:
            for dp_el in dp_container.findall("drill-path"):
                dp_name = dp_el.get("name") or ""
                dp_fields = [f.text or "" for f in dp_el.findall("field")]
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
                fields=fields,
                calculated_fields=calculated_fields,
                parameters=parameters,
                drill_paths=drill_paths,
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

        used_fields: List[FieldRef] = []
        datasource_name: str | None = None

        view_el = ws_el.find(".//view")
        if view_el is not None:
            ds_dep_els = view_el.findall("datasource-dependencies")
            for dep_el in ds_dep_els:
                if datasource_name is None:
                    datasource_name = dep_el.get("datasource")
                for col_el in dep_el.findall("column"):
                    col_name = col_el.get("name") or ""
                    used_fields.append(
                        FieldRef(
                            name=col_name,
                            datatype=col_el.get("datatype"),
                            role=col_el.get("role"),
                        )
                    )

        analytics_features = _detect_analytics_features(
            ws_el, used_fields
        )

        result.append(
            WorksheetInventory(
                name=ws_name,
                datasource_name=datasource_name,
                used_fields=used_fields,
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

    Mutates ``datasources`` in-place (replaces entries).
    """
    ds_by_name = {ds.name: (i, ds) for i, ds in enumerate(datasources)}

    for ws in worksheets:
        if not ws.datasource_name or ws.datasource_name not in ds_by_name:
            continue
        idx, ds = ds_by_name[ws.datasource_name]
        existing_names = {f.name for f in ds.fields}
        # Also exclude calculated fields and parameters
        existing_names |= {c.name for c in ds.calculated_fields}
        existing_names |= {p.name for p in ds.parameters}

        new_fields: List[FieldRef] = []
        for wf in ws.used_fields:
            if wf.name not in existing_names:
                existing_names.add(wf.name)
                new_fields.append(wf)

        if new_fields:
            added_names = ", ".join(
                f.name.strip("[]") for f in new_fields
            )
            warnings.append(
                f"Data source {ds.name!r}: backfilled "
                f"{len(new_fields)} field(s) from worksheet "
                f"usage ({added_names})."
            )
            replaced = ds.model_copy(
                update={"fields": list(ds.fields) + new_fields}
            )
            datasources[idx] = replaced
            ds_by_name[ws.datasource_name] = (idx, replaced)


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


_FIELD_REF_RE = re.compile(r"\[([^\[\]]+)\]")


def _extract_field_references(formula: str) -> List[str]:
    """Extract Tableau field references of the form [FieldName] from a formula."""
    return list(dict.fromkeys(f"[{m}]" for m in _FIELD_REF_RE.findall(formula)))
