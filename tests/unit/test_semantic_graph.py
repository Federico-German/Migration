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
