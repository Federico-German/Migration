"""Tableau MCP integration for the LangGraph migration agent.

Provides tool set composition for three input modes:
- offline: only custom tools (read_twb_file, write_lookml_file, etc.)
- live: custom tools + Tableau MCP tools
- both: custom tools + Tableau MCP tools + local .twb file access

MCP tool loading is asynchronous and done at graph startup time.
This module handles synchronous tool set composition only.
"""
from __future__ import annotations
from tableau_migrate.knowledge.search import search_lookml_docs, search_tableau_docs
from tableau_migrate.agent.tools import (
    check_field_references,
    read_twb_file,
    validate_lookml_syntax,
    write_lookml_file,
)
from langchain_core.tools import tool

import logging
from typing import Any

logger = logging.getLogger(__name__)


_Mode = str


_FIELD_DEFAULTS: dict[str, Any] = {
    "original_name": "",
    "lookml_type": "dimension",
    "datatype": "string",
    "sql": None,
    "label": "",
    "description": None,
    "migration_risk": "high",
    "confidence": 0.0,
    "reasoning": "New view created by LLM for LOD expression.",
    "needs_human_review": True,
    "formula": None,
    "primary_key": False,
    "hidden": False,
    "value_format_name": None,
    "timeframes": None,
    "measure_type": None,
    "is_parameter": False,
    "param_type": None,
    "param_default": None,
    "param_allowed_values": None,
}


def _backfill_field_defaults(field: dict) -> dict:
    """Return a copy of *field* with all required FieldSchema keys present.

    Values the LLM already supplied are preserved; only missing keys are set
    to sensible defaults.  ``original_name`` and ``label`` default to the
    field's own ``name`` when absent.
    """
    out = dict(_FIELD_DEFAULTS)
    out.update(field)
    if not out["original_name"]:
        out["original_name"] = out["name"]
    if not out["label"]:
        out["label"] = out["name"].replace("_", " ").title()
    return out


def _backfill_new_view(view: dict, parent_ds_name: str) -> dict:
    """Return a copy of *view* with required ViewSchema keys and backfilled fields."""
    out = dict(view)
    out.setdefault("source_datasource", parent_ds_name)
    out.setdefault("hierarchies", [])
    out["fields"] = [_backfill_field_defaults(
        f) for f in out.get("fields", [])]
    return out


def _normalize_relationship(rel: dict) -> dict:
    """Normalize LLM-generated relationship dicts to match RelationshipSchema.

    The LLM may use ``from_view``/``to_view`` instead of the expected
    ``left_view``/``right_view``, or ``join_key`` instead of ``join_field``.
    This function maps common aliases to the canonical field names.
    """
    _ALIASES: dict[str, str] = {
        "from_view": "left_view",
        "to_view": "right_view",
        "source_view": "left_view",
        "target_view": "right_view",
        "join_key": "join_field",
        "join_keys": "join_field",
        "join_on": "join_field",
        "type": "relationship",
        "cardinality": "relationship",
    }
    out: dict = {}
    for key, val in rel.items():
        canonical = _ALIASES.get(key, key)
        if canonical not in out:
            out[canonical] = val
    # Coerce join_field from list to string (LLM sometimes returns a list)
    if isinstance(out.get("join_field"), list):
        out["join_field"] = ", ".join(str(f) for f in out["join_field"])
    # Defaults for required fields the LLM may omit
    out.setdefault("confidence", 0.7)
    out.setdefault("reasoning", "Inferred by LLM during enrichment.")
    out.setdefault("relationship", "many_to_one")
    out.setdefault("join_field", "unknown")
    return out


def _merge_semantic_model(existing: dict, incoming: dict) -> dict:
    """Merge an LLM-enriched model into the existing baseline.

    Strategy:
    - **Fields**: start from ALL baseline fields; overlay enriched
      versions matched by ``name`` or ``original_name``.
    - **Relationships**: normalized and replaced wholesale (the baseline
      starts with none).
    - **Warnings**: deduplicated union.
    """
    import logging
    log = logging.getLogger(__name__)

    merged = dict(existing)

    # --- preserve extra keys from incoming ---
    _HANDLED = {"views", "relationships", "warnings"}
    for k, v in incoming.items():
        if k not in _HANDLED:
            merged[k] = v

    # --- build lookup of base views ---
    base_views_by_name = {
        v["name"]: v for v in existing.get("views", [])
    }
    incoming_views = {
        v.get("name", ""): v
        for v in incoming.get("views", [])
    }

    log.info(
        "merge: base_views=%s incoming_views=%s",
        list(base_views_by_name.keys()),
        list(incoming_views.keys()),
    )

    merged_views = []
    matched_incoming = set()

    for vname, base_view in base_views_by_name.items():
        inc_view = incoming_views.get(vname)
        if inc_view is None:
            merged_views.append(base_view)
            continue

        matched_incoming.add(vname)

        # Build index of incoming fields by name + original_name
        inc_by_name: dict[str, dict] = {}
        for f in inc_view.get("fields", []):
            inc_by_name[f["name"]] = f
            orig = f.get("original_name", "")
            if orig:
                inc_by_name[orig] = f

        base_fields = base_view.get("fields", [])
        log.info(
            "merge view %r: base=%d fields, incoming=%d fields",
            vname, len(base_fields),
            len(inc_view.get("fields", [])),
        )

        # Start from all baseline fields, overlay enriched
        merged_fields = []
        seen_names: set[str] = set()

        for bf in base_fields:
            bname = bf["name"]
            borig = bf.get("original_name", "")
            enriched = (
                inc_by_name.get(bname)
                or inc_by_name.get(borig)
            )
            if enriched and enriched["name"] not in seen_names:
                # Overlay: start from baseline, update with
                # non-None enriched values to preserve schema
                merged_f = dict(bf)
                for k, v in enriched.items():
                    if v is not None or k not in merged_f:
                        merged_f[k] = v
                # Restore baseline-authoritative fields for unsupported
                # fields — the LLM must never reclassify these.
                if bf.get("lookml_type") == "unsupported":
                    merged_f["lookml_type"] = "unsupported"
                    merged_f["needs_human_review"] = True
                    merged_f["migration_risk"] = "high"
                merged_fields.append(merged_f)
                seen_names.add(merged_f["name"])
            elif bname not in seen_names:
                merged_fields.append(bf)
                seen_names.add(bname)

        # Add new fields from LLM not in baseline
        for f in inc_view.get("fields", []):
            if f["name"] not in seen_names:
                merged_fields.append(f)
                seen_names.add(f["name"])

        log.info(
            "merge view %r result: %d fields",
            vname, len(merged_fields),
        )

        merged_view = dict(base_view)
        merged_view["fields"] = merged_fields
        merged_views.append(merged_view)

    # Views added by LLM that weren't in the baseline — backfill required schema fields
    parent_ds_name = next(
        (v.get("source_datasource", "") for v in existing.get("views", [])),
        "",
    )
    for vname, v in incoming_views.items():
        if vname not in matched_incoming:
            merged_views.append(_backfill_new_view(v, parent_ds_name))

    merged["views"] = merged_views

    # --- merge relationships (normalize keys) ---
    raw_rels = incoming.get("relationships", [])
    merged["relationships"] = [
        _normalize_relationship(r) for r in raw_rels
    ]

    # --- merge warnings ---
    base_warnings = set(existing.get("warnings", []))
    inc_warnings = set(incoming.get("warnings", []))
    merged["warnings"] = sorted(base_warnings | inc_warnings)

    return merged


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
        """Merge enriched fields into the baseline semantic model.

        The incoming model is merged with the existing baseline:
        - Fields present in both are updated to the enriched version
        - Baseline fields not touched by the LLM are preserved
        - Relationship keys are normalized to match RelationshipSchema
        """
        existing = store.get("model", {})
        ex_views = existing.get("views", [])
        ex_n = len(ex_views[0].get("fields", [])) if ex_views else 0
        inc_views = model.get("views", [])
        inc_n = len(inc_views[0].get("fields", [])) if inc_views else 0
        inc_vnames = [v.get("name", "?") for v in inc_views]
        ex_vnames = [v.get("name", "?") for v in ex_views]
        logger.debug(
            "existing: %d views (%d fields) names=%s  |  "
            "incoming: %d views (%d fields) names=%s",
            len(ex_views), ex_n, ex_vnames,
            len(inc_views), inc_n, inc_vnames)
        store["model"] = _merge_semantic_model(existing, model)
        views = store["model"].get("views", [])
        n = len(views[0].get("fields", [])) if views else 0
        logger.debug(
            "merged: %d views (%d fields)", len(views), n)
        return {"success": True, "merged_fields": n}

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
