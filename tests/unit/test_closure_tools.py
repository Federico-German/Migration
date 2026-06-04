"""Tests for closure-based tool scoping (Task 18.2)."""
import tempfile
import os
import pytest


class TestMakeSemanticModelTools:
    """18.2.1 — _make_semantic_model_tools uses provided store, not global."""

    def test_tools_write_to_provided_store(self):
        from tableau_migrate.agent.mcp import _make_semantic_model_tools
        store = {}
        tools = _make_semantic_model_tools(store)
        tool_map = {t.name: t for t in tools}
        tool_map["update_semantic_model"].invoke({"model": {"views": []}})
        model = store.get("model")
        assert model["views"] == []
        assert "relationships" in model
        assert "warnings" in model

    def test_tools_read_from_provided_store(self):
        from tableau_migrate.agent.mcp import _make_semantic_model_tools
        store = {"model": {"views": ["existing"]}}
        tools = _make_semantic_model_tools(store)
        tool_map = {t.name: t for t in tools}
        result = tool_map["read_semantic_model"].invoke({})
        assert result == {"views": ["existing"]}

    def test_two_stores_do_not_interfere(self):
        from tableau_migrate.agent.mcp import _make_semantic_model_tools
        store_a = {}
        store_b = {}
        tools_a = _make_semantic_model_tools(store_a)
        tools_b = _make_semantic_model_tools(store_b)
        map_a = {t.name: t for t in tools_a}
        map_b = {t.name: t for t in tools_b}
        map_a["update_semantic_model"].invoke({"model": {"source": "A"}})
        map_b["update_semantic_model"].invoke({"model": {"source": "B"}})
        assert store_a["model"].get("source") == "A"
        assert store_b["model"].get("source") == "B"

    def test_tools_returned_include_update_and_read(self):
        from tableau_migrate.agent.mcp import _make_semantic_model_tools
        tools = _make_semantic_model_tools({})
        names = {t.name for t in tools}
        assert "update_semantic_model" in names
        assert "read_semantic_model" in names


class TestMakeWriteTool:
    """18.2.2 — _make_write_tool captures path+content in closure AND writes to disk."""

    def test_write_tool_captures_in_artifacts_dict(self):
        from tableau_migrate.agent.mcp import _make_write_tool
        artifacts = {}
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "orders.view.lkml")
            write_tool = _make_write_tool(artifacts)
            write_tool.invoke({"path": path, "content": "view: orders {}"})
            assert path in artifacts
            assert artifacts[path] == "view: orders {}"

    def test_write_tool_also_writes_to_disk(self):
        from tableau_migrate.agent.mcp import _make_write_tool
        artifacts = {}
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "orders.view.lkml")
            write_tool = _make_write_tool(artifacts)
            write_tool.invoke({"path": path, "content": "view: orders {}"})
            assert os.path.exists(path)
            with open(path) as f:
                assert f.read() == "view: orders {}"

    def test_write_tool_returns_success(self):
        from tableau_migrate.agent.mcp import _make_write_tool
        artifacts = {}
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "test.lkml")
            write_tool = _make_write_tool(artifacts)
            result = write_tool.invoke(
                {"path": path, "content": "view: test {}"})
            assert result.get("success") is True

    def test_two_invocations_accumulate_in_same_dict(self):
        from tableau_migrate.agent.mcp import _make_write_tool
        artifacts = {}
        with tempfile.TemporaryDirectory() as tmpdir:
            write_tool = _make_write_tool(artifacts)
            p1 = os.path.join(tmpdir, "a.lkml")
            p2 = os.path.join(tmpdir, "b.lkml")
            write_tool.invoke({"path": p1, "content": "view: a {}"})
            write_tool.invoke({"path": p2, "content": "view: b {}"})
            assert len(artifacts) == 2
            assert artifacts[p1] == "view: a {}"
            assert artifacts[p2] == "view: b {}"


class TestPerPhaseToolSubsets:
    """18.2.3 — get_analyze_tools and get_generate_tools return correct subsets."""

    def test_analyze_tools_include_required_tools(self):
        from tableau_migrate.agent.mcp import get_analyze_tools
        tools = get_analyze_tools({})
        names = {t.name for t in tools}
        assert "search_tableau_docs" in names
        assert "search_lookml_docs" in names
        assert "update_semantic_model" in names
        assert "read_semantic_model" in names

    def test_analyze_tools_exclude_write_lookml(self):
        from tableau_migrate.agent.mcp import get_analyze_tools
        tools = get_analyze_tools({})
        names = {t.name for t in tools}
        assert "write_lookml_file" not in names

    def test_generate_tools_include_required_tools(self):
        from tableau_migrate.agent.mcp import get_generate_tools
        artifacts = {}
        tools = get_generate_tools(artifacts)
        names = {t.name for t in tools}
        assert "write_lookml_file" in names
        assert "validate_lookml_syntax" in names
        assert "check_field_references" in names
        assert "search_lookml_docs" in names
        assert "read_semantic_model" in names

    def test_generate_tools_exclude_update_semantic_model(self):
        from tableau_migrate.agent.mcp import get_generate_tools
        tools = get_generate_tools({})
        names = {t.name for t in tools}
        assert "update_semantic_model" not in names

    def test_generate_write_tool_uses_provided_artifacts_dict(self):
        from tableau_migrate.agent.mcp import get_generate_tools
        artifacts = {}
        tools = get_generate_tools(artifacts)
        tool_map = {t.name: t for t in tools}
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "view.lkml")
            tool_map["write_lookml_file"].invoke(
                {"path": path, "content": "view: x {}"}
            )
            assert path in artifacts
