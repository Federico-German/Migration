"""Agent tools for the LangGraph migration agent.

Tools are plain Python functions. They are exposed to the LangGraph agent
via langchain_core.tools.tool decorator when wired into the graph.
This module keeps the implementations pure (testable without LangGraph).
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from tableau_migrate.ingestion.errors import (
    MissingWorkbookError,
    UnsupportedFileTypeError,
)
from tableau_migrate.ingestion.loader import load_workbook
from tableau_migrate.inventory.extractor import extract_inventory
from tableau_migrate.lookml.agg_utils import (
    _AGG_FUNCTION_RE as _AGG_DIM_RE,
)

_SENSITIVE_KEYS = frozenset({
    "server", "dbname", "password", "token", "secret",
    "api_key", "connection_string", "host",
})

_FIELD_REF_RE = re.compile(r"\$\{(?!TABLE\b)([a-zA-Z_][a-zA-Z0-9_]*)\}")

_LOOKML_BRACE_RE = re.compile(r"[{}]")
_LOOKML_REQUIRED_DOUBLE_SEMICOLON = re.compile(r"sql\s*:[^;]+(?<!\s);(?!;)")

_semantic_model_store: dict[str, Any] = {}


def read_twb_file(path: str) -> dict[str, Any]:
    """Parse a Tableau .twb or .twbx file and return the raw inventory.

    Args:
        path: Filesystem path to a .twb or .twbx file.

    Returns:
        A dict containing datasources, worksheets, dashboards, and warnings.
        On error, returns {"error": "<message>"}.
    """
    try:
        doc = load_workbook(path)
        inventory = extract_inventory(doc)
    except (UnsupportedFileTypeError, MissingWorkbookError) as exc:
        return {"error": str(exc)}
    except FileNotFoundError:
        return {"error": f"File not found: {path}"}
    except Exception as exc:
        return {"error": f"Failed to parse workbook: {exc}"}

    return _inventory_to_dict(inventory)


def _inventory_to_dict(inventory: Any) -> dict[str, Any]:
    """Convert a WorkbookInventory Pydantic model to a plain dict."""
    raw = inventory.model_dump()
    return _redact_sensitive(raw)


def _redact_sensitive(obj: Any) -> Any:
    """Recursively redact sensitive keys from a dict/list structure."""
    if isinstance(obj, dict):
        return {
            k: ("[REDACTED]" if k.lower()
                in _SENSITIVE_KEYS else _redact_sensitive(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [_redact_sensitive(item) for item in obj]
    return obj


def write_lookml_file(path: str, content: str) -> dict[str, Any]:
    """Write LookML content to a file, creating parent directories as needed.

    Args:
        path: Destination file path.
        content: LookML content string to write.

    Returns:
        {"success": True, "path": path} on success,
        {"success": False, "error": "<message>"} on failure.
    """
    try:
        file_path = Path(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return {"success": True, "path": str(file_path)}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def validate_lookml_syntax(content: str) -> dict[str, Any]:
    """Check LookML content for syntax errors.

    Performs structural validation: brace balance and sql: double-semicolon
    terminator checks. Not a full LookML parser — catches the most common
    agent-generated errors.

    Args:
        content: LookML content string.

    Returns:
        {"valid": bool, "errors": list[str]}
    """
    errors: list[str] = []

    if not content.strip():
        errors.append("Content is empty.")
        return {"valid": False, "errors": errors}

    depth = 0
    for i, char in enumerate(content):
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth < 0:
                errors.append(
                    f"Unexpected closing brace '}}' at position {i}."
                )
                break

    if depth > 0:
        errors.append(f"Unclosed block: {depth} opening brace(s) not closed.")

    for match in _LOOKML_REQUIRED_DOUBLE_SEMICOLON.finditer(content):
        errors.append(
            f"SQL expression at position {match.start()} "
            "uses single ';' — LookML requires ';;' terminator."
        )

    known_types = {
        "string", "number", "yesno", "date", "time", "tier", "zipcode",
        "location", "distance", "duration",
        "sum", "count", "count_distinct", "average", "min", "max",
        "median", "percentile", "list", "percent_of_total", "running_total",
    }
    type_pattern = re.compile(r"type:\s*(\w+)")
    invalid_types = [
        m.group(1) for m in type_pattern.finditer(content)
        if m.group(1).lower() not in known_types
    ]
    for t in invalid_types:
        errors.append(f"Unknown LookML type: '{t}'.")

    # Detect aggregate functions inside dimension blocks
    # (?:\$\{[^}]*\}|[^}])* allows ${field} refs without stopping at their }
    dim_block_re = re.compile(
        r"dimension:\s+(\w+)\s*\{((?:\$\{[^}]*\}|[^}])*)\}",
        re.DOTALL,
    )
    sql_line_re = re.compile(r"sql:\s*(.+?);;", re.DOTALL)
    for dim_m in dim_block_re.finditer(content):
        dim_name = dim_m.group(1)
        body = dim_m.group(2)
        sql_m = sql_line_re.search(body)
        if sql_m:
            agg_hit = _AGG_DIM_RE.search(sql_m.group(1))
            if agg_hit:
                errors.append(
                    f"Aggregate function "
                    f"'{agg_hit.group(1).upper()}' "
                    f"in dimension '{dim_name}'."
                )

    return {"valid": len(errors) == 0, "errors": errors}


def check_field_references(
    content: str, known_fields: list[str]
) -> dict[str, Any]:
    """Check that all ${field_name} references in LookML content are resolvable.

    References to ${TABLE.column} are ignored (those are raw SQL).

    Args:
        content: LookML content string.
        known_fields: List of field names available in the current view/explore.

    Returns:
        {"valid": bool, "unresolved": list[str]}
    """
    refs = _FIELD_REF_RE.findall(content)
    known_set = set(known_fields)
    unresolved = [r for r in refs if r not in known_set]
    return {"valid": len(unresolved) == 0, "unresolved": unresolved}


def read_semantic_model() -> dict[str, Any]:
    """Read the current enriched semantic model from the in-process store.

    Returns:
        The current semantic model dict, or {} if not yet set.
    """
    return _semantic_model_store.get("model", {})


def update_semantic_model(model: dict[str, Any]) -> dict[str, Any]:
    """Write the enriched semantic model to the in-process store.

    Args:
        model: The enriched semantic model dict from the analyze phase.

    Returns:
        {"success": True}
    """
    _semantic_model_store["model"] = model
    return {"success": True}
