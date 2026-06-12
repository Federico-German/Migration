"""Semantic graph: builds and serializes a NetworkX-backed graph from a NormalizedWorkbook."""
from __future__ import annotations

import builtins
import hashlib
import json
import logging
from typing import Any, Dict, List

import networkx as nx
from pydantic import BaseModel, Field

from tableau_migrate.semantic.models import NormalizedSemanticLayer

_sorted = builtins.sorted


class SemanticNode(BaseModel):
    """A node in the semantic graph."""

    id: str
    type: str
    name: str
    label: str = ""
    metadata: Dict[str, Any] = Field(default_factory=dict)

    model_config = {"frozen": True}


class SemanticEdge(BaseModel):
    """A directed edge in the semantic graph."""

    source: str
    target: str
    type: str

    model_config = {"frozen": True}


class SemanticGraph:
    """Thin wrapper around a NetworkX DiGraph exposing Pydantic nodes/edges."""

    def __init__(self) -> None:
        self._g: nx.DiGraph = nx.DiGraph()

    def add_node(self, node: SemanticNode) -> None:
        self._g.add_node(node.id, **node.model_dump())

    def add_edge(self, edge: SemanticEdge) -> None:
        self._g.add_edge(edge.source, edge.target, type=edge.type)

    @property
    def nodes(self) -> List[SemanticNode]:
        return [
            SemanticNode(**data)
            for _, data in sorted(self._g.nodes(data=True))
        ]

    @property
    def edges(self) -> List[SemanticEdge]:
        return [
            SemanticEdge(source=u, target=v, type=data["type"])
            for u, v, data in sorted(
                self._g.edges(data=True), key=lambda x: (x[0], x[1])
            )
        ]

    def to_json(self, sorted: bool = True) -> str:
        """Serialize the graph to a deterministic JSON string.

        Returns:
            JSON string with ``nodes`` and ``edges`` arrays, sorted by ID.
        """
        nodes = [n.model_dump() for n in self.nodes]
        edges = [e.model_dump() for e in self.edges]
        if sorted:
            nodes = _sorted(nodes, key=lambda n: n["id"])
            edges = _sorted(edges, key=lambda e: (e["source"], e["target"]))
        return json.dumps({"nodes": nodes, "edges": edges}, sort_keys=True)


def build_graph(normalized: NormalizedSemanticLayer) -> SemanticGraph:
    """Build a semantic graph from a NormalizedSemanticLayer.

    Nodes: workbook, dashboard, worksheet, datasource, field
    Edges:
      - dashboard_contains_worksheet
      - worksheet_uses_field
      - calculated_field_depends_on_field
      - datasource_contains_field

    Args:
        normalized: A NormalizedSemanticLayer produced by normalization.

    Returns:
        A SemanticGraph populated with nodes and edges.
    """
    graph = SemanticGraph()

    # Workbook node
    graph.add_node(SemanticNode(
        id=normalized.id,
        type="workbook",
        name=normalized.name,
        label=normalized.label,
        metadata={
            "source_type": normalized.source_type,
            "datasource_count": len(normalized.datasources),
            "worksheet_count": len(normalized.worksheets),
            "dashboard_count": len(normalized.dashboards),
        },
    ))

    # Build field lookup: raw field name -> NormalizedField id (per datasource)
    # Key: (datasource_id, original_name) -> field_id
    field_id_by_raw: dict[tuple[str, str], str] = {}

    # Datasource nodes and field nodes
    for ds in normalized.datasources:
        ds_meta: Dict[str, Any] = {
            "field_count": len(ds.fields),
            "hierarchy_count": len(ds.hierarchies),
        }
        if ds.connection_class is not None:
            ds_meta["connection_class"] = ds.connection_class
        if ds.dbname is not None:
            ds_meta["database"] = ds.dbname
        if ds.server is not None:
            ds_meta["server"] = ds.server
        if ds.db_schema is not None:
            ds_meta["schema_name"] = ds.db_schema
        if ds.table_name is not None:
            ds_meta["table_name"] = ds.table_name
        if ds.custom_sql is not None:
            ds_meta["custom_sql"] = ds.custom_sql
        if ds.source_table is not None:
            ds_meta["source_table"] = ds.source_table
        graph.add_node(SemanticNode(
            id=ds.id,
            type="datasource",
            name=ds.name,
            label=ds.label,
            metadata=ds_meta,
        ))
        for field in ds.fields:
            field_meta: Dict[str, Any] = {
                "is_parameter": field.is_parameter,
                "referenced_fields": field.referenced_fields,
            }
            if field.datatype is not None:
                field_meta["datatype"] = field.datatype
            if field.role is not None:
                field_meta["role"] = field.role
            if field.formula is not None:
                field_meta["formula"] = field.formula
            if field.aggregation is not None:
                field_meta["aggregation"] = field.aggregation
            if field.calculation_class is not None:
                field_meta["calculation_class"] = field.calculation_class
            if field.original_tableau_name is not None:
                field_meta["original_tableau_name"] = field.original_tableau_name
            if field.is_parameter:
                if field.param_domain_type is not None:
                    field_meta["param_domain_type"] = field.param_domain_type
                if field.param_default_value is not None:
                    field_meta["param_default_value"] = field.param_default_value
            graph.add_node(SemanticNode(
                id=field.id,
                type="field",
                name=field.name,
                label=field.label,
                metadata=field_meta,
            ))
            graph.add_edge(SemanticEdge(
                source=ds.id,
                target=field.id,
                type="datasource_contains_field",
            ))
            # Index by label (original bracket-stripped name) for edge resolution
            field_id_by_raw[(ds.id, field.label)] = field.id
            field_id_by_raw[(ds.id, f"[{field.label}]")] = field.id

    # Hierarchy nodes and hierarchy_contains_field edges
    for ds in normalized.datasources:
        # Build a name→field_id lookup for this datasource
        field_id_by_norm_name: dict[str, str] = {
            field.name: field.id for field in ds.fields
        }
        for hier in ds.hierarchies:
            hier_raw = f"{ds.id}:{hier.name}"
            hier_id = "hierarchy_" + hashlib.sha256(
                hier_raw.encode()
            ).hexdigest()[:16]
            graph.add_node(SemanticNode(
                id=hier_id,
                type="hierarchy",
                name=hier.name,
                label=hier.label,
                metadata={"field_names": hier.field_names},
            ))
            graph.add_edge(SemanticEdge(
                source=ds.id,
                target=hier_id,
                type="datasource_contains_hierarchy",
            ))
            for fn in hier.field_names:
                field_id = field_id_by_norm_name.get(fn)
                if field_id:
                    graph.add_edge(SemanticEdge(
                        source=hier_id,
                        target=field_id,
                        type="hierarchy_contains_field",
                    ))

    # Build global field lookup for cross-datasource parameter resolution
    # Key: label or bracket-label -> field_id (global, all datasources)
    # Also indexes by normalized name so [sales_threshold] resolves too.
    field_id_by_raw_global: dict[str, str] = {}
    for ds in normalized.datasources:
        for field in ds.fields:
            field_id_by_raw_global[field.label] = field.id
            field_id_by_raw_global[f"[{field.label}]"] = field.id
            field_id_by_raw_global[field.name] = field.id
            field_id_by_raw_global[f"[{field.name}]"] = field.id
            if field.original_tableau_name:
                field_id_by_raw_global[
                    field.original_tableau_name
                ] = field.id

    # Calculated field nodes and dependency edges
    for ds in normalized.datasources:
        for field in ds.fields:
            if field.formula is None:
                continue
            # This is a calculated field
            for ref in field.referenced_fields:
                # ref is like "[Sales]"
                ref_id = field_id_by_raw.get((ds.id, ref))
                if ref_id and ref_id != field.id:
                    graph.add_edge(SemanticEdge(
                        source=field.id,
                        target=ref_id,
                        type="calculated_field_depends_on_field",
                    ))
                elif ref_id is None:
                    # Cross-datasource fallback (e.g. parameter references)
                    global_ref_id = field_id_by_raw_global.get(ref)
                    if global_ref_id and global_ref_id != field.id:
                        graph.add_edge(SemanticEdge(
                            source=field.id,
                            target=global_ref_id,
                            type="calculated_field_depends_on_parameter",
                        ))
                    elif global_ref_id is None:
                        _unresolved = [
                            f.id for ds in normalized.datasources
                            for f in ds.fields
                            if f.is_parameter and f.original_tableau_name is None
                        ]
                        if _unresolved:
                            logging.getLogger(__name__).warning(
                                "Cannot resolve ref %r for field %r: "
                                "one or more parameter fields have "
                                "original_tableau_name=None. "
                                "Ensure NormalizedField.original_tableau_name "
                                "is set for all is_parameter=True fields.",
                                ref, field.id,
                            )

    # Worksheet nodes
    # Build field lookup by raw name across all datasources for worksheet edges
    field_id_by_name_global: dict[str, str] = {}
    for ds in normalized.datasources:
        for field in ds.fields:
            field_id_by_name_global[field.label] = field.id
            field_id_by_name_global[f"[{field.label}]"] = field.id

    for ws in normalized.worksheets:
        ws_meta: Dict[str, Any] = {
            "used_field_count": len(ws.used_field_names),
        }
        if ws.datasource_name is not None:
            ws_meta["datasource_name"] = ws.datasource_name
        if ws.mark_type is not None:
            ws_meta["mark_type"] = ws.mark_type
        graph.add_node(SemanticNode(
            id=ws.id,
            type="worksheet",
            name=ws.name,
            label=ws.label,
            metadata=ws_meta,
        ))
        for raw_field_name in ws.used_field_names:
            field_id = field_id_by_name_global.get(raw_field_name)
            if field_id:
                graph.add_edge(SemanticEdge(
                    source=ws.id,
                    target=field_id,
                    type="worksheet_uses_field",
                ))

    # Worksheet lookup for dashboard edges
    ws_id_by_label: dict[str, str] = {
        ws.label: ws.id for ws in normalized.worksheets}

    # Dashboard nodes and containment edges
    for db in normalized.dashboards:
        graph.add_node(SemanticNode(
            id=db.id,
            type="dashboard",
            name=db.name,
            label=db.label,
            metadata={
                "worksheet_count": len(db.worksheet_names),
                "worksheet_names": list(db.worksheet_names),
            },
        ))
        for ws_name in db.worksheet_names:
            ws_id = ws_id_by_label.get(ws_name)
            if ws_id:
                graph.add_edge(SemanticEdge(
                    source=db.id,
                    target=ws_id,
                    type="dashboard_contains_worksheet",
                ))

    return graph
