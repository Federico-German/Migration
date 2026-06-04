"""Tests for Tableau MCP integration (Task 13)."""
from tableau_migrate.agent.mcp import (
    build_tool_set,
    detect_mode,
    get_custom_tools,
)


class TestInputModeDetection:
    """Three input modes: offline, live, both."""

    def test_offline_mode_detected_when_only_path(self):
        mode = detect_mode(input_path="/some/file.twb", mcp_credentials=None)
        assert mode == "offline"

    def test_live_mode_detected_when_only_mcp_credentials(self):
        creds = {"server": "https://tableau.example.com", "token": "xxx"}
        mode = detect_mode(input_path=None, mcp_credentials=creds)
        assert mode == "live"

    def test_both_mode_detected_when_path_and_mcp_credentials(self):
        creds = {"server": "https://tableau.example.com", "token": "xxx"}
        mode = detect_mode(input_path="/some/file.twb", mcp_credentials=creds)
        assert mode == "both"

    def test_offline_mode_with_empty_credentials(self):
        mode = detect_mode(input_path="/some/file.twb", mcp_credentials={})
        assert mode == "offline"


class TestToolSetComposition:
    """Offline mode has only custom tools; live/both add MCP tools."""

    def test_offline_mode_returns_custom_tools_only(self):
        tools = build_tool_set(mode="offline", mcp_tools=[])
        names = [t.name for t in tools]
        assert "read_twb_file" in names
        assert "write_lookml_file" in names
        assert "validate_lookml_syntax" in names
        assert "check_field_references" in names
        assert "search_tableau_docs" in names
        assert "search_lookml_docs" in names

    def test_offline_mode_has_no_mcp_tools(self):
        tools = build_tool_set(mode="offline", mcp_tools=[])
        names = [t.name for t in tools]
        assert "tableau_mcp" not in names

    def test_live_mode_includes_mcp_tools(self):
        from unittest.mock import MagicMock
        fake_mcp_tool = MagicMock()
        fake_mcp_tool.name = "tableau_query"
        tools = build_tool_set(mode="live", mcp_tools=[fake_mcp_tool])
        names = [t.name for t in tools]
        assert "tableau_query" in names

    def test_both_mode_includes_custom_and_mcp_tools(self):
        from unittest.mock import MagicMock
        fake_mcp_tool = MagicMock()
        fake_mcp_tool.name = "tableau_get_datasources"
        tools = build_tool_set(mode="both", mcp_tools=[fake_mcp_tool])
        names = [t.name for t in tools]
        assert "read_twb_file" in names
        assert "tableau_get_datasources" in names


class TestMissingCredentials:
    """Missing MCP credentials fall back to offline mode."""

    def test_none_credentials_means_offline(self):
        mode = detect_mode(input_path="/path/to/file.twb", mcp_credentials=None)
        assert mode == "offline"

    def test_custom_tools_are_always_available(self):
        tools = get_custom_tools()
        names = [t.name for t in tools]
        assert "read_twb_file" in names
        assert "write_lookml_file" in names
        assert "search_tableau_docs" in names
        assert "search_lookml_docs" in names
