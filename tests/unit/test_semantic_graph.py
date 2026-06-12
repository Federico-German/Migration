"""RED tests for semantic graph construction (tasks 6.1-6.7)."""

import json
import pytest


def _make_normalized(simple_workbook_path):
    """Helper: full pipeline from .twb to NormalizedWorkbook."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory

    doc = load_workbook(simple_workbook_path)
    inv = extract_inventory(doc)
    return normalize_inventory(inv)


def _make_normalized_with_drill_paths(workbook_with_drill_paths_path):
    """Helper: full pipeline from drill-paths fixture to NormalizedWorkbook."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory

    doc = load_workbook(workbook_with_drill_paths_path)
    inv = extract_inventory(doc)
    return normalize_inventory(inv)


# ---------------------------------------------------------------------------
# 6.1  All required node types exist for a normalized workbook
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_graph_contains_required_node_types(simple_workbook_path):
    """6.1 Required node types exist in the graph for a normalized workbook."""
    from tableau_migrate.semantic.graph import build_graph

    normalized = _make_normalized(simple_workbook_path)
    graph = build_graph(normalized)

    node_types = {n.type for n in graph.nodes}
    assert "workbook" in node_types
    assert "dashboard" in node_types
    assert "worksheet" in node_types
    assert "datasource" in node_types
    assert "field" in node_types


# ---------------------------------------------------------------------------
# 6.2  dashboard_contains_worksheet edges exist
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_graph_has_dashboard_contains_worksheet_edges(simple_workbook_path):
    """6.2 dashboard_contains_worksheet edges link dashboards to worksheets."""
    from tableau_migrate.semantic.graph import build_graph

    normalized = _make_normalized(simple_workbook_path)
    graph = build_graph(normalized)

    edge_types = {e.type for e in graph.edges}
    assert "dashboard_contains_worksheet" in edge_types


# ---------------------------------------------------------------------------
# 6.3  worksheet_uses_field edges exist
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_graph_has_worksheet_uses_field_edges(simple_workbook_path):
    """6.3 worksheet_uses_field edges link worksheets to fields they reference."""
    from tableau_migrate.semantic.graph import build_graph

    normalized = _make_normalized(simple_workbook_path)
    graph = build_graph(normalized)

    edge_types = {e.type for e in graph.edges}
    assert "worksheet_uses_field" in edge_types


# ---------------------------------------------------------------------------
# 6.4  calculated_field_depends_on_field edges exist
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_graph_has_calculated_field_dependency_edges(
    workbook_with_calculations_path,
):
    """6.4 calculated_field_depends_on_field edges exist for calc dependencies."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory
    from tableau_migrate.semantic.graph import build_graph

    doc = load_workbook(workbook_with_calculations_path)
    inv = extract_inventory(doc)
    normalized = normalize_inventory(inv)
    graph = build_graph(normalized)

    edge_types = {e.type for e in graph.edges}
    assert "calculated_field_depends_on_field" in edge_types


# ---------------------------------------------------------------------------
# 6.5  Graph JSON serializes to a stable shape (nodes + edges arrays)
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_graph_json_has_nodes_and_edges_arrays(simple_workbook_path):
    """6.5 Graph JSON contains a 'nodes' array and an 'edges' array."""
    from tableau_migrate.semantic.graph import build_graph

    normalized = _make_normalized(simple_workbook_path)
    graph = build_graph(normalized)
    serialized = graph.to_json()
    data = json.loads(serialized)

    assert "nodes" in data
    assert "edges" in data
    assert isinstance(data["nodes"], list)
    assert isinstance(data["edges"], list)

    # Each node has id, type, name
    for node in data["nodes"]:
        assert "id" in node
        assert "type" in node
        assert "name" in node

    # Each edge has source, target, type
    for edge in data["edges"]:
        assert "source" in edge
        assert "target" in edge
        assert "type" in edge


# ---------------------------------------------------------------------------
# 6.6  Two graph builds on identical input produce byte-identical JSON
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_graph_json_is_deterministic(simple_workbook_path):
    """6.6 Two graph builds on identical input produce byte-identical JSON."""
    from tableau_migrate.semantic.graph import build_graph

    normalized = _make_normalized(simple_workbook_path)
    json1 = build_graph(normalized).to_json()
    json2 = build_graph(normalized).to_json()

    assert json1 == json2


# ---------------------------------------------------------------------------
# 6.7  Semantic-graph build does not invoke the OpenAI mock
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# BUG-010  hierarchy nodes and edges in the semantic graph
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_graph_contains_hierarchy_nodes(workbook_with_drill_paths_path):
    """BUG-010: build_graph adds a 'hierarchy' node for each NormalizedHierarchy."""
    from tableau_migrate.semantic.graph import build_graph

    normalized = _make_normalized_with_drill_paths(
        workbook_with_drill_paths_path)
    graph = build_graph(normalized)

    hierarchy_nodes = [n for n in graph.nodes if n.type == "hierarchy"]
    names = {n.name for n in hierarchy_nodes}
    assert "location" in names
    assert "product" in names


@pytest.mark.unit
def test_graph_hierarchy_nodes_have_correct_labels(workbook_with_drill_paths_path):
    """BUG-010: hierarchy nodes carry the original Tableau label, not the snake_case name."""
    from tableau_migrate.semantic.graph import build_graph

    normalized = _make_normalized_with_drill_paths(
        workbook_with_drill_paths_path)
    graph = build_graph(normalized)

    location_node = next(n for n in graph.nodes if n.type ==
                         "hierarchy" and n.name == "location")
    assert location_node.label == "Location"


@pytest.mark.unit
def test_graph_has_hierarchy_contains_field_edges(workbook_with_drill_paths_path):
    """BUG-010: hierarchy_contains_field edges link hierarchy nodes to their field nodes."""
    from tableau_migrate.semantic.graph import build_graph

    normalized = _make_normalized_with_drill_paths(
        workbook_with_drill_paths_path)
    graph = build_graph(normalized)

    edge_types = {e.type for e in graph.edges}
    assert "hierarchy_contains_field" in edge_types

    hier_nodes = {n.id for n in graph.nodes if n.type ==
                  "hierarchy" and n.name == "location"}
    assert hier_nodes, "No 'location' hierarchy node found"

    location_id = next(iter(hier_nodes))
    location_edges = [e for e in graph.edges if e.source == location_id]
    assert len(location_edges) == 3  # region, state, city


@pytest.mark.unit
def test_graph_no_hierarchy_nodes_when_no_drill_paths(simple_workbook_path):
    """BUG-010: workbook with no drill-paths produces no hierarchy nodes or edges."""
    from tableau_migrate.semantic.graph import build_graph

    normalized = _make_normalized(simple_workbook_path)
    graph = build_graph(normalized)

    hierarchy_nodes = [n for n in graph.nodes if n.type == "hierarchy"]
    assert hierarchy_nodes == []
    hierarchy_edges = [e for e in graph.edges if e.type ==
                       "hierarchy_contains_field"]
    assert hierarchy_edges == []


@pytest.mark.unit
def test_graph_build_never_calls_openai(
    simple_workbook_path, openai_mock_that_fails, monkeypatch
):
    """6.7 Semantic graph construction must not invoke the OpenAI provider."""
    import tableau_migrate.semantic.graph as graph_module
    monkeypatch.setattr(
        graph_module, "_llm_provider", openai_mock_that_fails, raising=False
    )

    from tableau_migrate.semantic.graph import build_graph

    normalized = _make_normalized(simple_workbook_path)
    graph = build_graph(normalized)
    assert graph is not None


# ---------------------------------------------------------------------------
# Task 1.1 — SemanticNode.metadata field basics
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_semantic_node_metadata_defaults_to_empty_dict():
    """1.1a SemanticNode.metadata defaults to {}."""
    from tableau_migrate.semantic.graph import SemanticNode

    node = SemanticNode(id="x", type="workbook", name="x", label="X")
    assert node.metadata == {}


@pytest.mark.unit
def test_semantic_node_metadata_serializes_to_json():
    """1.1b SemanticNode with metadata round-trips through JSON."""
    from tableau_migrate.semantic.graph import SemanticNode

    node = SemanticNode(
        id="ds1", type="datasource", name="orders", label="Orders",
        metadata={"connection_class": "sqlserver", "field_count": 5},
    )
    data = json.loads(node.model_dump_json())
    assert data["metadata"]["connection_class"] == "sqlserver"
    assert data["metadata"]["field_count"] == 5


@pytest.mark.unit
def test_semantic_node_metadata_in_graph_json(simple_workbook_path):
    """1.1c Graph to_json() includes metadata key for each node."""
    from tableau_migrate.semantic.graph import build_graph

    normalized = _make_normalized(simple_workbook_path)
    graph = build_graph(normalized)
    data = json.loads(graph.to_json())
    for node in data["nodes"]:
        assert "metadata" in node, f"Node {node['id']} missing 'metadata' key"


# ---------------------------------------------------------------------------
# Task 2.1 — build_graph() metadata per node type
# ---------------------------------------------------------------------------

def _make_minimal_normalized(
    *,
    source_type="workbook",
    datasources=None,
    worksheets=None,
    dashboards=None,
):
    """Build a minimal NormalizedSemanticLayer inline (no file I/O)."""
    from tableau_migrate.semantic.models import (
        NormalizedSemanticLayer,
        NormalizedDatasource,
        NormalizedField,
        NormalizedWorksheet,
        NormalizedDashboard,
        NormalizedHierarchy,
    )
    return NormalizedSemanticLayer(
        id="wb1",
        name="test_workbook",
        label="Test Workbook",
        source_type=source_type,
        datasources=datasources or [],
        worksheets=worksheets or [],
        dashboards=dashboards or [],
    )


@pytest.mark.unit
def test_workbook_node_metadata():
    """2.1a Workbook node metadata contains counts and source_type."""
    from tableau_migrate.semantic.graph import build_graph
    from tableau_migrate.semantic.models import (
        NormalizedDatasource, NormalizedWorksheet, NormalizedDashboard,
    )

    normalized = _make_minimal_normalized(
        source_type="workbook",
        datasources=[
            NormalizedDatasource(id="ds1", name="orders", label="Orders"),
            NormalizedDatasource(id="ds2", name="products", label="Products"),
        ],
        worksheets=[
            NormalizedWorksheet(id="ws1", name="sheet1", label="Sheet 1"),
            NormalizedWorksheet(id="ws2", name="sheet2", label="Sheet 2"),
            NormalizedWorksheet(id="ws3", name="sheet3", label="Sheet 3"),
        ],
        dashboards=[
            NormalizedDashboard(id="db1", name="dash1", label="Dash 1"),
        ],
    )
    graph = build_graph(normalized)
    wb_node = next(n for n in graph.nodes if n.type == "workbook")
    assert wb_node.metadata["source_type"] == "workbook"
    assert wb_node.metadata["datasource_count"] == 2
    assert wb_node.metadata["worksheet_count"] == 3
    assert wb_node.metadata["dashboard_count"] == 1


@pytest.mark.unit
def test_datasource_node_metadata():
    """2.1b Datasource node metadata contains connection and table info + counts."""
    from tableau_migrate.semantic.graph import build_graph
    from tableau_migrate.semantic.models import (
        NormalizedDatasource, NormalizedField, NormalizedHierarchy,
    )

    ds = NormalizedDatasource(
        id="ds1",
        name="orders",
        label="Orders",
        connection_class="sqlserver",
        dbname="SalesDB",
        server="prod-server",
        db_schema="dbo",
        table_name="Orders",
        fields=[
            NormalizedField(id="f1", name="sales", label="Sales"),
            NormalizedField(id="f2", name="profit", label="Profit"),
        ],
        hierarchies=[
            NormalizedHierarchy(name="location", label="Location", field_names=[
                                "country", "state"]),
        ],
    )
    normalized = _make_minimal_normalized(datasources=[ds])
    graph = build_graph(normalized)
    ds_node = next(n for n in graph.nodes if n.type == "datasource")
    m = ds_node.metadata
    assert m["connection_class"] == "sqlserver"
    assert m["database"] == "SalesDB"
    assert m["server"] == "prod-server"
    assert m["schema_name"] == "dbo"
    assert m["table_name"] == "Orders"
    assert m["field_count"] == 2
    assert m["hierarchy_count"] == 1


@pytest.mark.unit
def test_field_node_metadata():
    """2.1c Field node metadata contains datatype, role, formula, aggregation."""
    from tableau_migrate.semantic.graph import build_graph
    from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

    field = NormalizedField(
        id="f1",
        name="profit_ratio",
        label="Profit Ratio",
        datatype="real",
        role="measure",
        formula="SUM([Profit]) / SUM([Sales])",
        aggregation="sum",
        is_parameter=False,
        calculation_class="arithmetic",
        referenced_fields=["[Profit]", "[Sales]"],
        original_tableau_name="[Profit Ratio]",
    )
    ds = NormalizedDatasource(id="ds1", name="orders",
                              label="Orders", fields=[field])
    normalized = _make_minimal_normalized(datasources=[ds])
    graph = build_graph(normalized)
    field_node = next(n for n in graph.nodes if n.id == "f1")
    m = field_node.metadata
    assert m["datatype"] == "real"
    assert m["role"] == "measure"
    assert m["formula"] == "SUM([Profit]) / SUM([Sales])"
    assert m["aggregation"] == "sum"
    assert m["is_parameter"] is False
    assert m["calculation_class"] == "arithmetic"
    assert m["referenced_fields"] == ["[Profit]", "[Sales]"]
    assert m["original_tableau_name"] == "[Profit Ratio]"


@pytest.mark.unit
def test_parameter_field_node_metadata():
    """2.1d Parameter field metadata includes param_domain_type and param_default_value."""
    from tableau_migrate.semantic.graph import build_graph
    from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

    field = NormalizedField(
        id="p1",
        name="threshold",
        label="Threshold",
        is_parameter=True,
        param_domain_type="range",
        param_default_value="10",
        original_tableau_name="[Parameter 1]",
    )
    ds = NormalizedDatasource(id="ds1", name="orders",
                              label="Orders", fields=[field])
    normalized = _make_minimal_normalized(datasources=[ds])
    graph = build_graph(normalized)
    param_node = next(n for n in graph.nodes if n.id == "p1")
    m = param_node.metadata
    assert m["is_parameter"] is True
    assert m["param_domain_type"] == "range"
    assert m["param_default_value"] == "10"


@pytest.mark.unit
def test_worksheet_node_metadata():
    """2.1e Worksheet node metadata contains datasource_name, mark_type, used_field_count."""
    from tableau_migrate.semantic.graph import build_graph
    from tableau_migrate.semantic.models import NormalizedWorksheet

    ws = NormalizedWorksheet(
        id="ws1",
        name="sales_sheet",
        label="Sales Sheet",
        datasource_name="orders",
        mark_type="bar",
        used_field_names=["Sales", "Profit", "Category"],
    )
    normalized = _make_minimal_normalized(worksheets=[ws])
    graph = build_graph(normalized)
    ws_node = next(n for n in graph.nodes if n.type == "worksheet")
    m = ws_node.metadata
    assert m["datasource_name"] == "orders"
    assert m["mark_type"] == "bar"
    assert m["used_field_count"] == 3


@pytest.mark.unit
def test_dashboard_node_metadata():
    """2.1f Dashboard node metadata contains worksheet_count and worksheet_names."""
    from tableau_migrate.semantic.graph import build_graph
    from tableau_migrate.semantic.models import NormalizedDashboard

    db = NormalizedDashboard(
        id="db1",
        name="sales_dashboard",
        label="Sales Dashboard",
        worksheet_names=["Sheet1", "Sheet2", "Sheet3"],
    )
    normalized = _make_minimal_normalized(dashboards=[db])
    graph = build_graph(normalized)
    db_node = next(n for n in graph.nodes if n.type == "dashboard")
    m = db_node.metadata
    assert m["worksheet_count"] == 3
    assert m["worksheet_names"] == ["Sheet1", "Sheet2", "Sheet3"]


@pytest.mark.unit
def test_hierarchy_node_metadata(workbook_with_drill_paths_path):
    """2.1g Hierarchy node metadata contains field_names."""
    from tableau_migrate.semantic.graph import build_graph

    normalized = _make_normalized_with_drill_paths(
        workbook_with_drill_paths_path)
    graph = build_graph(normalized)
    hier_node = next(
        (n for n in graph.nodes if n.type == "hierarchy" and n.name == "location"),
        None,
    )
    assert hier_node is not None
    assert "field_names" in hier_node.metadata
    assert isinstance(hier_node.metadata["field_names"], list)
    assert len(hier_node.metadata["field_names"]) > 0


# ---------------------------------------------------------------------------
# Task 2.2 — null metadata values are omitted
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_datasource_null_fields_omitted_from_metadata():
    """2.2 Null datasource fields are not included as keys in metadata."""
    from tableau_migrate.semantic.graph import build_graph
    from tableau_migrate.semantic.models import NormalizedDatasource

    ds = NormalizedDatasource(
        id="ds1",
        name="orders",
        label="Orders",
        connection_class=None,
        dbname=None,
        server=None,
        db_schema=None,
        table_name=None,
        custom_sql=None,
        source_table=None,
    )
    normalized = _make_minimal_normalized(datasources=[ds])
    graph = build_graph(normalized)
    ds_node = next(n for n in graph.nodes if n.type == "datasource")
    m = ds_node.metadata
    assert "connection_class" not in m
    assert "database" not in m
    assert "server" not in m
    assert "schema_name" not in m
    assert "table_name" not in m
    assert "custom_sql" not in m
    assert "source_table" not in m
