"""Tableau MCP integration for the LangGraph migration agent.

Provides tool set composition for three input modes:
- offline: only custom tools (read_twb_file, write_lookml_file, etc.)
- live: custom tools + Tableau MCP tools
- both: custom tools + Tableau MCP tools + local .twb file access

MCP tool loading is asynchronous and done at graph startup time.
This module handles synchronous tool set composition only.
"""
from __future__ import annotations

from typing import Any

from langchain_core.tools import tool

from tableau_migrate.agent.tools import (
    check_field_references,
    read_twb_file,
    validate_lookml_syntax,
    write_lookml_file,
)
from tableau_migrate.knowledge.search import search_lookml_docs, search_tableau_docs

_Mode = str


def _make_semantic_model_tools(store: dict) -> list:
    """Create read/update semantic model tools scoped to the provided store.

    Uses a closure over ``store`` so each phase invocation has its own
    isolated semantic model state (no global _semantic_model_store).

    Args:
        store: Mutable dict used as the backing store.  Pass in an empty
               dict for a fresh store, or a pre-populated one to share
               state across tools.

    Returns:
        List of two LangChain tools: ``read_semantic_model`` and
        ``update_semantic_model``.
    """
    @tool
    def read_semantic_model() -> dict:
        """Read the current enriched semantic model from the phase store."""
        return store.get("model", {})

    @tool
    def update_semantic_model(model: dict) -> dict:
        """Write the enriched semantic model to the phase store."""
        store["model"] = model
        return {"success": True}

    read_semantic_model.name = "read_semantic_model"
    update_semantic_model.name = "update_semantic_model"
    return [read_semantic_model, update_semantic_model]


def _make_write_tool(artifacts: dict) -> object:
    """Create a write_lookml_file tool that captures writes in ``artifacts``.

    The returned tool writes content to disk via the normal
    ``write_lookml_file`` implementation AND records the
    ``{path: content}`` pair in the ``artifacts`` closure dict so the
    phase function can collect generated artifacts without reading them
    back from disk.

    Args:
        artifacts: Mutable dict that accumulates written files.

    Returns:
        A single LangChain tool named ``write_lookml_file``.
    """
    @tool
    def write_lookml_file_closure(path: str, content: str) -> dict:
        """Write LookML content to a file and capture it in the artifacts store."""
        result = write_lookml_file(path, content)
        if result.get("success"):
            artifacts[path] = content
        return result

    write_lookml_file_closure.name = "write_lookml_file"
    return write_lookml_file_closure


def get_analyze_tools(store: dict) -> list:
    """Return the tool set for the analyze phase.

    Includes knowledge search tools and scoped semantic model tools.
    Does NOT include write_lookml_file (generate phase only).

    Args:
        store: Backing dict for the semantic model closure.

    Returns:
        List of LangChain tools for the analyze phase.
    """
    @tool
    def tool_search_tableau_docs(query: str) -> str:
        """Search the Tableau knowledge base for documentation."""
        return search_tableau_docs(query)

    @tool
    def tool_search_lookml_docs(query: str) -> str:
        """Search the LookML knowledge base for documentation."""
        return search_lookml_docs(query)

    tool_search_tableau_docs.name = "search_tableau_docs"
    tool_search_lookml_docs.name = "search_lookml_docs"

    return [
        tool_search_tableau_docs,
        tool_search_lookml_docs,
        *_make_semantic_model_tools(store),
    ]


def get_generate_tools(artifacts: dict) -> list:
    """Return the tool set for the generate phase.

    Includes a closure-scoped write_lookml_file, validation tools,
    knowledge search, and read-only semantic model access.

    Args:
        artifacts: Backing dict that accumulates generated file content.

    Returns:
        List of LangChain tools for the generate phase.
    """
    @tool
    def tool_validate_lookml_syntax(content: str) -> dict:
        """Validate LookML content for syntax errors."""
        return validate_lookml_syntax(content)

    @tool
    def tool_check_field_references(content: str, known_fields: list) -> dict:
        """Check that all ${field} references resolve to known fields."""
        return check_field_references(content, known_fields)

    @tool
    def tool_search_lookml_docs(query: str) -> str:
        """Search the LookML knowledge base for documentation."""
        return search_lookml_docs(query)

    tool_validate_lookml_syntax.name = "validate_lookml_syntax"
    tool_check_field_references.name = "check_field_references"
    tool_search_lookml_docs.name = "search_lookml_docs"

    read_store: dict = {}
    sem_tools = _make_semantic_model_tools(read_store)
    read_tool = next(t for t in sem_tools if t.name == "read_semantic_model")

    return [
        _make_write_tool(artifacts),
        tool_validate_lookml_syntax,
        tool_check_field_references,
        tool_search_lookml_docs,
        read_tool,
    ]


def detect_mode(
    input_path: str | None,
    mcp_credentials: dict[str, Any] | None,
) -> _Mode:
    """Detect which input mode to use based on provided config.

    Args:
        input_path: Path to a local .twb/.twbx file, or None.
        mcp_credentials: Dict with Tableau server credentials, or None/empty.

    Returns:
        One of "offline", "live", or "both".
    """
    has_path = bool(input_path)
    has_mcp = bool(mcp_credentials)

    if has_path and has_mcp:
        return "both"
    if has_mcp:
        return "live"
    return "offline"


def get_custom_tools() -> list:
    """Return the set of custom (non-MCP) agent tools as LangChain tools.

    These tools are always available regardless of mode.
    """
    @tool
    def tool_read_twb_file(path: str) -> dict:
        """Parse a Tableau .twb or .twbx workbook file and return inventory."""
        return read_twb_file(path)

    @tool
    def tool_write_lookml_file(path: str, content: str) -> dict:
        """Write LookML content to a file, creating parent directories."""
        return write_lookml_file(path, content)

    @tool
    def tool_validate_lookml_syntax(content: str) -> dict:
        """Validate LookML content for syntax errors."""
        return validate_lookml_syntax(content)

    @tool
    def tool_check_field_references(content: str, known_fields: list) -> dict:
        """Check that all ${field} references in LookML resolve to known fields."""
        return check_field_references(content, known_fields)

    @tool
    def tool_search_tableau_docs(query: str) -> str:
        """Search the Tableau knowledge base for documentation."""
        return search_tableau_docs(query)

    @tool
    def tool_search_lookml_docs(query: str) -> str:
        """Search the LookML knowledge base for documentation."""
        return search_lookml_docs(query)

    tool_read_twb_file.name = "read_twb_file"
    tool_write_lookml_file.name = "write_lookml_file"
    tool_validate_lookml_syntax.name = "validate_lookml_syntax"
    tool_check_field_references.name = "check_field_references"
    tool_search_tableau_docs.name = "search_tableau_docs"
    tool_search_lookml_docs.name = "search_lookml_docs"

    return [
        tool_read_twb_file,
        tool_write_lookml_file,
        tool_validate_lookml_syntax,
        tool_check_field_references,
        tool_search_tableau_docs,
        tool_search_lookml_docs,
    ]


def build_tool_set(
    mode: _Mode,
    mcp_tools: list,
) -> list:
    """Compose the full tool set for the given input mode.

    Args:
        mode: One of "offline", "live", or "both".
        mcp_tools: Pre-loaded MCP tool list (empty list for offline mode).

    Returns:
        Combined list of LangChain-compatible tool objects.
    """
    custom = get_custom_tools()

    if mode == "offline":
        return custom

    return custom + list(mcp_tools)
