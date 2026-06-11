"""Tests for knowledge base search tools (Task 5)."""
from tableau_migrate.knowledge.search import search_lookml_docs, search_tableau_docs


class TestSearchTableauDocs:
    """Tests for search_tableau_docs tool."""

    def test_query_matches_function_name(self):
        result = search_tableau_docs("WINDOW_SUM")
        assert "WINDOW_SUM" in result
        assert len(result) > 50

    def test_query_matches_concept(self):
        result = search_tableau_docs("LOD expression FIXED")
        assert "FIXED" in result
        assert len(result) > 50

    def test_no_match_returns_helpful_message(self):
        result = search_tableau_docs("nonexistent_function_xyz_123")
        assert "No relevant documentation found" in result or "no relevant" in result.lower()

    def test_query_matches_aggregation(self):
        result = search_tableau_docs("SUM aggregation")
        assert "SUM" in result

    def test_query_matches_data_types(self):
        result = search_tableau_docs("STRING INTEGER REAL data types")
        assert any(word in result for word in [
                   "STRING", "INTEGER", "REAL", "data type"])

    def test_query_matches_table_calc_unsupported(self):
        result = search_tableau_docs("RUNNING_TOTAL table calculation")
        assert "UNSUPPORTED" in result or "unsupported" in result.lower()

    def test_returns_string(self):
        result = search_tableau_docs("SUM")
        assert isinstance(result, str)

    def test_empty_query_returns_message(self):
        result = search_tableau_docs("")
        assert isinstance(result, str)
        assert len(result) > 0


class TestSearchLookmlDocs:
    """Tests for search_lookml_docs tool."""

    def test_query_matches_lookml_syntax(self):
        result = search_lookml_docs("dimension_group time")
        assert "dimension_group" in result or "timeframes" in result

    def test_query_matches_migration_pattern(self):
        result = search_lookml_docs("aggregate ratio measure")
        assert "ratio" in result.lower() or "number" in result.lower()

    def test_query_matches_measure_types(self):
        result = search_lookml_docs("count distinct measure")
        assert "count_distinct" in result or "count" in result.lower()

    def test_query_matches_naming_conventions(self):
        result = search_lookml_docs("naming conventions snake_case")
        assert "snake" in result.lower() or "naming" in result.lower()

    def test_no_match_returns_helpful_message(self):
        result = search_lookml_docs("nonexistent_lookml_thing_xyz_789")
        assert "No relevant documentation found" in result or "no relevant" in result.lower()

    def test_returns_string(self):
        result = search_lookml_docs("dimension")
        assert isinstance(result, str)

    def test_query_matches_migration_pitfall(self):
        result = search_lookml_docs("fanout join one_to_many")
        assert any(word in result.lower() for word in [
                   "fanout", "fan-out", "join", "one_to_many", "relationship"])


class TestSearchLookmlDocsDashboards:
    """Tests for dashboard-specific knowledge in search_lookml_docs."""

    def test_query_matches_dashboard_listen_block(self):
        result = search_lookml_docs("dashboard filter listen")
        assert "listen" in result.lower()

    def test_query_matches_dashboard_visualization_types(self):
        result = search_lookml_docs(
            "looker_bar looker_pie looker_line dashboard")
        assert "looker_bar" in result or "looker_column" in result

    def test_query_matches_dashboard_layout(self):
        result = search_lookml_docs("dashboard layout newspaper")
        assert "newspaper" in result.lower() or "layout" in result.lower()


class TestToolInterfaceBackendAgnostic:
    """Verify both tools have stable, backend-agnostic interfaces."""

    def test_search_tableau_docs_signature(self):
        import inspect
        sig = inspect.signature(search_tableau_docs)
        params = list(sig.parameters.keys())
        assert params == ["query"], f"Expected ['query'], got {params}"
        assert sig.return_annotation in (
            str, inspect.Parameter.empty) or sig.return_annotation == "str"

    def test_search_lookml_docs_signature(self):
        import inspect
        sig = inspect.signature(search_lookml_docs)
        params = list(sig.parameters.keys())
        assert params == ["query"], f"Expected ['query'], got {params}"

    def test_search_tableau_docs_returns_str(self):
        result = search_tableau_docs("SUM")
        assert isinstance(result, str)

    def test_search_lookml_docs_returns_str(self):
        result = search_lookml_docs("dimension")
        assert isinstance(result, str)

    def test_both_tools_callable_with_same_interface(self):
        for tool in [search_tableau_docs, search_lookml_docs]:
            result = tool("test query")
            assert isinstance(result, str)
