"""Phase node functions for the LangGraph migration agent.

Each function implements one phase of the migration:
  ingest → analyze → generate → validate

Phase functions are pure state-in / state-out transforms. They are called
by LangGraph as node functions.
"""
from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path
from typing import Any

from tableau_migrate.config import _PROVIDER_DEFAULTS
from tableau_migrate.decisions.engine import DecisionEngine, DecisionItem
from tableau_migrate.agent.baseline import build_deterministic_baseline
from tableau_migrate.agent.descriptions import _enrich_descriptions
from tableau_migrate.agent.llm import build_chat_model
from tableau_migrate.agent.mcp import get_analyze_tools, get_generate_tools
from tableau_migrate.agent.prompts import get_system_prompt
from tableau_migrate.agent.react import _run_react_loop
from tableau_migrate.agent.reasoning import create_reasoning_record
from tableau_migrate.agent.schemas import EnrichedSemanticModel
from tableau_migrate.agent.tools import (
    read_twb_file,
    validate_lookml_syntax,
    write_lookml_file,
)
from tableau_migrate.validation.runner import (
    ValidationReport,
    _write_validation_report,
)
from tableau_migrate.validation.checks import (
    ValidationResult as _ValidationResult,
)
from tableau_migrate.ingestion.discovery import scan_input_folder
from tableau_migrate.ingestion.errors import NoTableauFilesError
from tableau_migrate.ingestion.loader import load_datasource, load_workbook
from tableau_migrate.inventory.extractor import (
    extract_datasource_file,
    extract_inventory,
)
from tableau_migrate.inventory.merge import merge_tds_into_workbook
from tableau_migrate.inventory.models import WorkbookInventory
from tableau_migrate.lookml.dashboard import render_dashboard
from tableau_migrate.semantic.graph import build_graph as build_semantic_graph
from tableau_migrate.semantic.models import NormalizedSemanticLayer
from tableau_migrate.semantic.normalize import normalize_inventory

logger = logging.getLogger(__name__)


def _inject_hierarchy_lookml(content: str, hierarchies: list[dict]) -> str:
    """Deterministically inject set: blocks and drill_fields into LLM-generated LookML.

    Injects set: blocks after the first opening brace / sql_table_name line,
    and appends drill_fields to each measure block that does not already have one.
    Is a no-op when hierarchies is empty or content is empty.

    Args:
        content: LookML view content string written by the LLM.
        hierarchies: List of dicts with keys ``name``, ``label``, ``field_names``.

    Returns:
        Updated LookML string.
    """
    if not hierarchies or not content:
        return content

    # --- Build set: blocks ---
    set_lines: list[str] = []
    for h in hierarchies:
        fields_csv = ", ".join(h.get("field_names", []))
        set_lines.append(f"  set: {h['name']}_drill {{")
        set_lines.append(f"    fields: [{fields_csv}]")
        set_lines.append("  }")
        set_lines.append("")
    set_block = "\n".join(set_lines)

    # Inject after sql_table_name ;; line (or after first { if none)
    if ";;" in content:
        inject_re = re.compile(r"(\s*sql_table_name:[^\n]+;;[^\n]*)")
        match = inject_re.search(content)
        if match:
            insert_pos = match.end()
            content = content[:insert_pos] + "\n\n" + \
                set_block + content[insert_pos:]
        else:
            # Fallback: after first {
            brace_pos = content.index("{")
            insert_pos = content.index("\n", brace_pos) + 1
            content = content[:insert_pos] + "\n" + \
                set_block + content[insert_pos:]
    else:
        brace_pos = content.index("{")
        insert_pos = content.index("\n", brace_pos) + 1
        content = content[:insert_pos] + "\n" + \
            set_block + content[insert_pos:]

    # --- Inject drill_fields into measure blocks ---
    drill_refs = ", ".join(f"{h['name']}_drill*" for h in hierarchies)
    drill_line = f"    drill_fields: [{drill_refs}]"

    # Use a brace-depth scanner to find measure block boundaries so that
    # ${TABLE} references (which contain '}') are not mistaken for block ends.
    header_re = re.compile(r"^  measure:\s*\S+\s*\{", re.MULTILINE)
    result_parts: list[str] = []
    pos = 0
    for m in header_re.finditer(content):
        result_parts.append(content[pos:m.start()])
        # Scan forward to find the matching closing brace
        depth = 0
        i = m.start()
        block_start = m.start()
        while i < len(content):
            if content[i] == "{":
                depth += 1
            elif content[i] == "}":
                depth -= 1
                if depth == 0:
                    block = content[block_start:i + 1]
                    if "drill_fields:" not in block:
                        block = block[:-1] + drill_line + "\n  }"
                    result_parts.append(block)
                    pos = i + 1
                    break
            i += 1
        else:
            # No matching closing brace found — leave as-is
            result_parts.append(content[block_start:])
            pos = len(content)

    result_parts.append(content[pos:])
    content = "".join(result_parts)

    return content


def _inject_missing_fields(
    content: str,
    fields: list[dict],
) -> str:
    """Deterministically inject LookML blocks for fields the LLM dropped.

    Scans *content* for ``dimension:``, ``measure:``, and
    ``dimension_group:`` blocks.  Any field in *fields* that has no
    matching block is rendered deterministically and appended before the
    closing ``}`` of the view.

    Only injects fields that have a ``sql`` value and a non-unsupported
    ``lookml_type``.  Skips parameters and hidden fields.
    """
    if not content or not fields:
        return content

    # Collect field names already present in the LookML
    present = set(re.findall(
        r"(?:dimension|measure|dimension_group|parameter):\s+"
        r"(\S+)\s*\{",
        content,
    ))

    missing_blocks: list[str] = []
    for f in fields:
        name = f.get("name", "")
        if name in present:
            continue
        lookml_type = f.get("lookml_type", "")
        if lookml_type in ("unsupported", "parameter", "derived_table"):
            continue
        sql = f.get("sql")
        if not sql:
            continue

        label = f.get("label", name)
        description = f.get("description")
        datatype = (f.get("datatype") or "string").lower()

        if lookml_type == "dimension_group":
            timeframes = f.get("timeframes") or [
                "raw", "date", "week", "month", "quarter", "year"
            ]
            tf_csv = ", ".join(timeframes)
            lines = [
                f"  dimension_group: {name} {{",
                "    type: time",
                f"    timeframes: [{tf_csv}]",
                f"    sql: {sql} ;;",
                f'    label: "{label}"',
            ]
        elif lookml_type == "measure":
            m_type = f.get("measure_type") or "number"
            lines = [
                f"  measure: {name} {{",
                f'    label: "{label}"',
                f"    type: {m_type}",
                f"    sql: {sql} ;;",
            ]
        else:
            # dimension
            type_map = {
                "string": "string", "integer": "number",
                "real": "number", "date": "string",
                "datetime": "string", "boolean": "yesno",
            }
            lkml_dt = type_map.get(datatype, "string")
            lines = [
                f"  dimension: {name} {{",
                f'    label: "{label}"',
                f"    type: {lkml_dt}",
                f"    sql: {sql} ;;",
            ]

        if description:
            desc_escaped = description.replace('"', '\\"')
            lines.append(f'    description: "{desc_escaped}"')
        lines.append("  }")
        missing_blocks.append("\n".join(lines))

    if not missing_blocks:
        return content

    # Insert before the final closing brace of the view
    last_brace = content.rfind("}")
    if last_brace == -1:
        return content
    injection = "\n\n" + "\n\n".join(missing_blocks) + "\n"
    return content[:last_brace] + injection + content[last_brace:]


def _resolve_parent_view_name(
    view_name: str,
    views: list[dict],
    relationships: list[dict],
) -> str | None:
    """Deterministically resolve the parent view name for a derived table view.

    Resolution order:
    1. Scan relationships for an entry where ``right_view == view_name``;
       return its ``left_view``.
    2. Fallback: find the first non-derived-table view (``sql_table_name`` is
       not None) whose ``source_datasource`` matches the target view's
       ``source_datasource``; return its ``name``.
    3. Return ``None`` if neither path produces a result.

    Args:
        view_name: Name of the derived-table view to resolve.
        views: All views from the semantic model (list of dicts).
        relationships: All relationships from the semantic model (list of dicts).

    Returns:
        Parent view name string, or ``None`` if unresolvable.
    """
    for rel in relationships:
        if rel.get("right_view") == view_name:
            return rel.get("left_view")

    target_source = None
    for view in views:
        if view.get("name") == view_name:
            target_source = view.get("source_datasource")
            break

    if target_source is not None:
        for view in views:
            if (
                view.get("name") != view_name
                and view.get("sql_table_name") is not None
                and view.get("source_datasource") == target_source
            ):
                return view.get("name")

    return None


def _fix_derived_table_source(content: str, parent_view_name: str) -> str:
    """Replace any ``${<wrong>.SQL_TABLE_NAME}`` references with the correct parent.

    Uses a regex substitution so that all occurrences are patched, regardless
    of the wrong name the LLM wrote.  Is a no-op when no ``SQL_TABLE_NAME``
    reference is present.

    Args:
        content: LookML view content string written by the LLM.
        parent_view_name: The correct parent view name to substitute in.

    Returns:
        Updated LookML string.
    """
    return re.sub(
        r"\$\{[^}]+\.SQL_TABLE_NAME\}",
        f"${{{parent_view_name}.SQL_TABLE_NAME}}",
        content,
    )


def _fix_custom_sql_derived_table(content: str, custom_sql: str) -> str:
    """Replace or inject the correct derived_table block for a custom SQL view.

    Removes any existing ``sql_table_name:`` line and any existing
    ``derived_table: { ... }`` block, then injects the correct block
    (with the extracted custom SQL) immediately after the opening
    ``view: <name> {`` line.

    Args:
        content: LookML view content string written by the LLM.
        custom_sql: The raw SQL text extracted from the Tableau workbook.

    Returns:
        Updated LookML string with the correct derived_table block.
    """
    lines = content.splitlines()

    cleaned: list[str] = []
    skip_until_brace = False
    for line in lines:
        stripped = line.strip()
        if skip_until_brace:
            if stripped == "}":
                skip_until_brace = False
            continue
        if re.match(r"\s*sql_table_name\s*:", line):
            continue
        if re.match(r"\s*derived_table\s*:\s*\{", line):
            skip_until_brace = True
            continue
        cleaned.append(line)

    derived_block = [
        "  derived_table: {",
        f"    sql: {custom_sql} ;;",
        "  }",
    ]

    result: list[str] = []
    inserted = False
    for line in cleaned:
        result.append(line)
        if not inserted and re.match(r"\s*view\s*:\s*\S+\s*\{", line):
            result.extend(derived_block)
            inserted = True

    if not inserted:
        result = derived_block + result

    return "\n".join(result)


_AGG_FIELD_RE = re.compile(
    r"^(SUM|AVG|COUNT|MIN|MAX|COUNT_DISTINCT)\(\$\{TABLE\}\.([^)]+)\)$",
    re.IGNORECASE,
)


def _resolve_derived_table_sql_columns(
    view: dict,
) -> dict[str, tuple[str, str]]:
    """Extract aggregate column mappings from a derived-table view's fields.

    Scans fields whose ``sql`` matches ``AGG(${TABLE}.column)``.  Returns
    a dict mapping field name → ``(AGG_UPPER, raw_column)`` for each match.

    Args:
        view: A view dict from the semantic model.

    Returns:
        Mapping of ``{ field_name: (agg_func, raw_column) }``.
        Empty dict when no aggregate fields are found.
    """
    result: dict[str, tuple[str, str]] = {}
    for field in view.get("fields", []):
        sql = field.get("sql")
        if not sql:
            continue
        m = _AGG_FIELD_RE.match(sql.strip())
        if m:
            agg_func = m.group(1).upper()
            raw_col = m.group(2)
            result[field["name"]] = (agg_func, raw_col)
    return result


def _fix_derived_table_sql_body(
    content: str,
    column_map: dict[str, tuple[str, str]],
) -> str:
    """Replace ``AGG(alias)`` with ``AGG(raw_col) AS alias`` in derived-table SQL.

    When the LLM writes ``SUM(total_sales) AS total_sales`` it is aggregating
    the alias instead of the raw source column.  This function deterministically
    patches each such occurrence using the ``column_map`` produced by
    ``_resolve_derived_table_sql_columns``.

    Already-correct expressions (``SUM(sales) AS total_sales``) are left
    unchanged because the pattern only matches when the column argument equals
    the alias name.

    Args:
        content: LookML view content string written by the LLM.
        column_map: Mapping of ``{ alias: (AGG_UPPER, raw_column) }``.

    Returns:
        Updated LookML string.
    """
    if not column_map:
        return content

    for alias, (agg, raw_col) in column_map.items():
        if raw_col == alias:
            continue
        pattern = re.compile(
            r"(?<!\w)" + re.escape(agg) + r"\s*\(\s*"
            + re.escape(alias) + r"\s*\)",
            re.IGNORECASE,
        )
        replacement = f"{agg}({raw_col}) AS {alias}"
        content = pattern.sub(replacement, content)

    return content


def render_model_content(
    view_names: list[str],
    relationships: list[dict],
    connection_name: str,
) -> str:
    """Render a LookML model file with connection, includes, and explores.

    Args:
        view_names: List of view names to include and expose.
        relationships: List of relationship dicts with keys ``from_view``,
            ``to_view``, ``type``, and ``sql_on``.
        connection_name: Value for the ``connection:`` declaration.

    Returns:
        A string containing valid LookML model file content.
    """
    joins_by_from: dict[str, list[dict]] = {}
    for rel in relationships:
        from_v = rel.get("from_view", "")
        joins_by_from.setdefault(from_v, []).append(rel)

    lines: list[str] = [f'connection: "{connection_name}"', ""]
    for vn in sorted(view_names):
        lines.append(f'include: "/views/{vn}.view.lkml"')
    lines.append("")
    for vn in sorted(view_names):
        label = vn.replace("_", " ").title()
        lines.append(f"explore: {vn} {{")
        lines.append(f'  label: "{label}"')
        for rel in joins_by_from.get(vn, []):
            to_v = rel.get("to_view", "")
            rel_type = rel.get("type", "many_to_one")
            sql_on = rel.get("sql_on", "")
            lines.append(f"  join: {to_v} {{")
            lines.append(f"    relationship: {rel_type}")
            lines.append(f"    sql_on: {sql_on} ;;")
            lines.append("  }")
        lines.append("}")
        lines.append("")
    return "\n".join(lines)


def _get_enrich_token_usage(
    descriptions: dict,
) -> dict[str, int]:
    """Return token usage for description enrichment.

    Currently returns zero usage as a placeholder; actual token counts
    from ``.batch()`` responses are not yet surfaced by LangChain's
    structured output API. This function exists as a seam for patching
    in tests and future instrumentation.

    Args:
        descriptions: The description map returned by ``_enrich_descriptions``.

    Returns:
        Dict with ``input_tokens``, ``output_tokens``, ``total_tokens``.
    """
    return {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}


def _ingest_from_folder(
    folder_path: Path,
) -> tuple[dict[str, Any], str]:
    """Load and merge Tableau files from a folder, returning (inventory_dict, source_type).

    Discovers .twb/.twbx and .tds/.tdsx files in the folder, loads them,
    merges if both are present, and returns the raw inventory dict and
    source_type string.
    """
    try:
        scan = scan_input_folder(folder_path)
    except NoTableauFilesError as exc:
        return {"error": str(exc), "warnings": []}, "workbook"

    source_type: str
    wb_inventory: WorkbookInventory

    if scan.twb_path and scan.tds_path:
        source_type = "combined"
        wb_doc = load_workbook(scan.twb_path)
        wb_inventory = extract_inventory(wb_doc)
        tds_doc = load_datasource(scan.tds_path)
        tds_ds = extract_datasource_file(tds_doc)
        wb_inventory = merge_tds_into_workbook(wb_inventory, [tds_ds])
        wb_inventory = wb_inventory.model_copy(
            update={"warnings": list(wb_inventory.warnings) + scan.warnings}
        )
    elif scan.twb_path:
        source_type = "workbook"
        wb_doc = load_workbook(scan.twb_path)
        wb_inventory = extract_inventory(wb_doc)
        wb_inventory = wb_inventory.model_copy(
            update={"warnings": list(wb_inventory.warnings) + scan.warnings}
        )
    else:
        source_type = "datasource"
        tds_doc = load_datasource(scan.tds_path)
        tds_ds = extract_datasource_file(tds_doc)
        wb_inventory = WorkbookInventory(
            workbook_name=scan.tds_path.stem,
            datasources=[tds_ds],
            worksheets=[],
            dashboards=[],
            warnings=scan.warnings,
        )

    return wb_inventory.model_dump(), source_type


def run_ingest_phase(state: dict[str, Any]) -> dict[str, Any]:
    """Ingest phase: parse the Tableau workbook and store raw inventory.

    Accepts either:
    - A directory path: scans for .twb/.twbx and .tds/.tdsx, merges if both present.
    - A single .twb/.twbx file path: legacy behavior (source_type="workbook").

    Returns:
        Partial state update with ``raw_inventory`` populated.
    """
    logger = state.get("config", {}).get("run_logger")
    t0 = time.perf_counter()
    if logger:
        logger.emit({"event": "phase_start", "phase": "ingest"})

    input_path = Path(state.get("input_path", ""))
    source_type = "workbook"

    if input_path.is_dir():
        inventory, source_type = _ingest_from_folder(input_path)
    else:
        inventory = read_twb_file(str(input_path))

    normalized_model_json = ""
    semantic_graph_json = ""
    if not inventory.get("error"):
        try:
            wb_inventory = WorkbookInventory.model_validate(inventory)
            normalized = normalize_inventory(
                wb_inventory, source_type=source_type)
            sem_graph = build_semantic_graph(normalized)
            normalized_model_json = normalized.model_dump_json()
            semantic_graph_json = sem_graph.to_json()
        except Exception as exc:
            logger_obj = state.get("config", {}).get("run_logger")
            if logger_obj:
                logger_obj.emit({
                    "event": "ingest_normalization_error",
                    "error": str(exc),
                })

    duration_ms = int((time.perf_counter() - t0) * 1000)
    if logger:
        logger.emit({
            "event": "phase_end",
            "phase": "ingest",
            "duration_ms": duration_ms,
        })
    return {
        "raw_inventory": inventory,
        "normalized_model": normalized_model_json,
        "semantic_graph_json": semantic_graph_json,
    }


def run_analyze_phase(state: dict[str, Any]) -> dict[str, Any]:
    """Analyze phase: deterministic baseline + LLM enrichment.

    For each datasource in the raw inventory:
    1. Build a deterministic baseline model (no LLM).
    2. Seed the ReAct store with the baseline.
    3. Run a ReAct loop so the LLM can enrich the baseline.
    4. Validate the store model; fall back to baseline on failure.
    5. Append a ``ReasoningRecord`` to the reasoning log.

    Merges all per-datasource views into one combined semantic model.

    Returns:
        Partial state update with ``semantic_model`` and ``reasoning_log``.
    """
    run_logger = state.get("config", {}).get("run_logger")
    t0 = time.perf_counter()
    if run_logger:
        run_logger.emit({"event": "phase_start", "phase": "analyze"})

    _cfg = state.get("config", {})
    _provider = _cfg.get("llm_provider", "openai")
    _model = _cfg.get("llm_model") or _PROVIDER_DEFAULTS.get(
        _provider, "gpt-4.1")
    llm = _cfg.get("llm") or build_chat_model(
        provider=_provider, model_name=_model)

    # Prefer normalized_model from ingest phase; fall back to raw_inventory
    normalized_model_json: str = state.get("normalized_model", "")
    datasources_iter: list[Any] = []
    use_normalized = False
    ingest_source_type: str = "workbook"
    _normalized_wb: Any = None

    if normalized_model_json:
        try:
            normalized_wb = NormalizedSemanticLayer.model_validate_json(
                normalized_model_json
            )
            datasources_iter = list(normalized_wb.datasources)
            ingest_source_type = normalized_wb.source_type or "workbook"
            use_normalized = True
            _normalized_wb = normalized_wb
        except Exception:
            pass

    if not use_normalized:
        raw_inventory: dict[str, Any] = state.get("raw_inventory", {})
        try:
            wb_inv = WorkbookInventory.model_validate(raw_inventory)
            normalized_wb = normalize_inventory(wb_inv)
            datasources_iter = list(normalized_wb.datasources)
            _normalized_wb = normalized_wb
        except Exception:
            datasources_iter = []

    system_prompt = get_system_prompt("analyze")
    reasoning_log: list[dict] = []
    all_views: list[dict] = []
    all_relationships: list[dict] = []
    all_warnings: list[str] = []

    # Build parameter_context: maps original Tableau bracket name → normalized
    # LookML name, so calculated fields get {% parameter name %} liquid tags.
    parameter_context: dict[str, str] = {}
    for _ds in datasources_iter:
        for _f in _ds.fields:
            if _f.is_parameter:
                if _f.original_tableau_name:
                    parameter_context[_f.original_tableau_name] = _f.name
                parameter_context[f"[{_f.label}]"] = _f.name
                parameter_context[f"[{_f.name}]"] = _f.name

    logger.debug(
        "Starting analyze phase with %d datasource(s)",
        len(datasources_iter))
    for ds_idx, ds in enumerate(datasources_iter):
        ds_name = ds.name
        logger.debug(
            "=== datasource %d/%d: '%s' ===",
            ds_idx + 1, len(datasources_iter), ds_name)

        # 1. Build deterministic baseline — always succeeds
        baseline = build_deterministic_baseline(
            ds, parameter_context=parameter_context
        )
        baseline_dump = baseline

        # Count fields for user message summary
        baseline_fields = baseline.get("views", [{}])[0].get(
            "fields", []
        ) if baseline.get("views") else []
        n_classified = sum(
            1 for f in baseline_fields
            if not f.get("needs_human_review", False)
        )
        n_review = len(baseline_fields) - n_classified

        # 2. Seed the store with the baseline
        store: dict = {"model": baseline_dump}
        tools = get_analyze_tools(store)

        # 3. Build user message with baseline stats summary
        user_msg = (
            f"Enrich the semantic model for datasource '{ds_name}'.\n"
            f"A deterministic baseline has been pre-loaded: "
            f"{n_classified} fields classified, "
            f"{n_review} needing review.\n"
            f"Read the baseline with read_semantic_model, enrich it, "
            f"then call update_semantic_model with the enriched model."
        )

        logger.debug("ds='%s' — entering ReAct loop", ds_name)
        react_result = _run_react_loop(
            llm=llm,
            tools=tools,
            system_prompt=system_prompt,
            user_message=user_msg,
            max_iterations=8,
            logger=run_logger,
            phase="analyze",
            context=ds_name,
        )
        logger.debug(
            "ds='%s' — ReAct loop done (%d iters)",
            ds_name, react_result['iterations'])

        # 4. Prefer store model (LLM-enriched); fall back to baseline
        # Also restore any hierarchies the LLM may have dropped.
        ds_dump = None
        store_model = store.get("model", {})
        if store_model and store_model.get("views"):
            # Restore baseline hierarchies into store views so the LLM
            # cannot silently drop them.
            baseline_views = baseline_dump.get("views", [])
            store_views = store_model.get("views", [])
            for sv, bv in zip(store_views, baseline_views):
                if not sv.get("hierarchies") and bv.get("hierarchies"):
                    sv["hierarchies"] = bv["hierarchies"]
                elif bv.get("hierarchies"):
                    # Merge: add any baseline hierarchies missing from store
                    store_hier_names = {
                        h["name"] for h in sv.get("hierarchies", [])
                    }
                    for bh in bv["hierarchies"]:
                        if bh["name"] not in store_hier_names:
                            sv.setdefault("hierarchies", []).append(bh)
            try:
                enriched = EnrichedSemanticModel(**store_model)
                ds_dump = enriched.model_dump()
            except Exception as exc:
                logger.warning(
                    "Store model validation failed for %r: %s",
                    ds_name, exc,
                )
                if run_logger:
                    run_logger.emit({
                        "event": "analyze_store_validation_error",
                        "datasource": ds_name,
                        "error": str(exc),
                    })

        llm_reasoning = react_result.get("reasoning_texts", [])

        if ds_dump is None or not ds_dump.get("views"):
            # Fall back to deterministic baseline
            ds_dump = baseline_dump
            reasoning_chain = [
                f"LLM enrichment produced no valid views for '{ds_name}'.",
                "Falling back to deterministic baseline.",
            ] + llm_reasoning
            confidence = 0.5
        else:
            reasoning_chain = llm_reasoning or [
                f"Ran ReAct loop for datasource '{ds_name}'.",
            ]
            reasoning_chain.append(
                f"Found {len(ds_dump.get('views', []))} view(s)."
            )
            confidence = 0.85

        # 5. Description enrichment pass — fills undescribed fields
        ds_fields = [
            f
            for v in ds_dump.get("views", [])
            for f in v.get("fields", [])
        ]
        n_undescribed = sum(1 for f in ds_fields if not f.get("description"))
        logger.debug(
            "ds='%s' — starting description enrichment "
            "(%d undescribed of %d fields)",
            ds_name, n_undescribed, len(ds_fields))
        enrich_descriptions = _enrich_descriptions(llm, ds_fields, ds_name)
        logger.debug(
            "ds='%s' — description enrichment done (%d descriptions)",
            ds_name, len(enrich_descriptions))
        enrich_token_usage = _get_enrich_token_usage(enrich_descriptions)

        if enrich_descriptions:
            for view in ds_dump.get("views", []):
                for field in view.get("fields", []):
                    if field.get("description") is None:
                        desc = enrich_descriptions.get(field["name"])
                        if desc is not None:
                            field["description"] = desc

        n_described = sum(
            1 for f in ds_fields if f.get("description") is not None
        )
        n_total = len(ds_fields)
        reasoning_chain.append(
            f"Description enrichment: {n_described}/{n_total} fields described."
        )

        all_views.extend(ds_dump.get("views", []))
        all_relationships.extend(ds_dump.get("relationships", []))
        all_warnings.extend(ds_dump.get("warnings", []))

        combined_token_usage = {
            "input_tokens": (
                react_result["token_usage"].get("input_tokens", 0)
                + enrich_token_usage.get("input_tokens", 0)
            ),
            "output_tokens": (
                react_result["token_usage"].get("output_tokens", 0)
                + enrich_token_usage.get("output_tokens", 0)
            ),
            "total_tokens": (
                react_result["token_usage"].get("total_tokens", 0)
                + enrich_token_usage.get("total_tokens", 0)
            ),
        }

        logger.debug("ds='%s' — done", ds_name)
        record = create_reasoning_record(
            phase="analyze",
            decision=f"semantic analysis for datasource '{ds_name}'",
            reasoning_chain=reasoning_chain,
            alternatives_considered=[],
            confidence=confidence,
            token_usage=combined_token_usage,
        )
        reasoning_log.append(dict(record))

    # Merge join_relationships from NormalizedSemanticLayer (deterministic,
    # extracted from join tree — no LLM calls).
    if _normalized_wb is not None:
        for jr in getattr(_normalized_wb, "join_relationships", []):
            all_relationships.append({
                "left_view": jr.left_view,
                "right_view": jr.right_view,
                "join_field": "",
                "relationship": jr.relationship,
                "sql_on": jr.sql_on,
                "join_type": jr.join_type,
                "confidence": 1.0,
                "reasoning": "Join relationship extracted from Tableau XML.",
            })

    logger.debug(
        "All datasources done. %d views, %d relationships.",
        len(all_views), len(all_relationships))
    semantic_model = {
        "views": all_views,
        "relationships": all_relationships,
        "warnings": all_warnings,
        "source_type": ingest_source_type,
    }

    duration_ms = int((time.perf_counter() - t0) * 1000)
    if run_logger:
        run_logger.emit({
            "event": "phase_end",
            "phase": "analyze",
            "duration_ms": duration_ms,
        })
    return {
        "semantic_model": semantic_model,
        "reasoning_log": reasoning_log,
    }


def _build_decide_reason(field: dict[str, Any]) -> str:
    """Build a human-readable audit-trail reason for a field decision.

    Prefers the LLM-generated ``reasoning`` when present.  Falls back to
    a deterministic description derived from source metadata.
    """
    llm_reasoning: str = field.get("reasoning") or ""
    if llm_reasoning and llm_reasoning.strip().lower() not in {
        "classified", "", "none",
    }:
        return llm_reasoning.strip()

    formula: str | None = field.get("formula")
    lookml_type: str = field.get("lookml_type", "dimension")
    datatype: str = field.get("datatype", "")
    primary_key: bool = field.get("primary_key", False)
    measure_type: str | None = field.get("measure_type")

    if formula:
        if lookml_type == "unsupported":
            return (
                f"Formula contains an unsupported Tableau construct "
                f"(e.g. LOD expression) that has no direct LookML equivalent: "
                f"{formula}"
            )
        return (
            f"Calculated field inferred as {lookml_type} from formula "
            f"(role={field.get('datatype', 'unknown')}, "
            f"formula: {formula})"
        )

    parts = [
        f"role={field.get('lookml_type', 'unknown')} from source metadata"]
    if datatype:
        parts.append(f"datatype={datatype}")
    if primary_key:
        parts.append("detected as primary key by name heuristic")
    if measure_type:
        parts.append(f"measure_type={measure_type}")
    if datatype in ("date", "datetime"):
        parts.append("mapped to dimension_group with standard timeframes")
    if datatype == "boolean":
        parts.append("type: yesno inferred from boolean datatype")
    return "; ".join(parts)


def _build_decide_assumptions(field: dict[str, Any]) -> str:
    """Build an explicit assumptions string for a field.

    Returns an empty string when there are no meaningful assumptions.
    """
    formula: str | None = field.get("formula")
    lookml_type: str = field.get("lookml_type", "dimension")
    datatype: str = field.get("datatype", "")
    measure_type: str | None = field.get("measure_type")
    primary_key: bool = field.get("primary_key", False)

    assumptions: list[str] = []

    if formula and lookml_type == "measure":
        if "/" in formula:
            assumptions.append(
                "Division-by-zero not guarded; downstream LookML "
                "should add a NULLIF or CASE guard on the denominator"
            )
        if "DATEDIFF" in formula.upper():
            assumptions.append(
                "Date difference computed as absolute days; "
                "NULL dates will produce NULL (not zero)"
            )
        if "SUM" not in formula.upper() and "AVG" not in formula.upper():
            assumptions.append(
                "No explicit aggregation in formula; LookML will wrap "
                "in SUM by default — verify aggregation intent"
            )

    if primary_key:
        assumptions.append(
            "Chosen as primary key based on field name heuristic "
            "(e.g. contains 'id'); confirm against actual grain"
        )

    if datatype == "boolean":
        assumptions.append(
            "Rendered as type: yesno; Tableau source uses string 'Yes'/'No' "
            "which is coerced to boolean"
        )

    if datatype in ("date", "datetime"):
        assumptions.append(
            "Timeframes default to [date, week, month, quarter, year]; "
            "adjust if dashboard drills require different granularity"
        )

    return "; ".join(assumptions)


def run_decide_phase(state: dict[str, Any]) -> dict[str, Any]:
    """Decide phase: run every classified field through DecisionEngine.

    Iterates all views and fields in ``semantic_model``, creates a
    ``DecisionItem`` per field, and calls ``DecisionEngine.process()``.

    Each field's ``object_id`` is view-qualified (``view_name.field_name``)
    to avoid ambiguity when multiple views share field names.

    Returns:
        Partial state update with ``decision_log``, ``unsupported_features``,
        and ``warnings`` (under key ``"decide"``).
    """
    semantic_model: dict[str, Any] = state.get("semantic_model", {})
    mode: str = state.get("mode", "auto")
    confidence_threshold: float = state.get("config", {}).get(
        "confidence_threshold", 0.8
    )

    engine = DecisionEngine(
        mode=mode, confidence_threshold=confidence_threshold)

    decision_log: list[dict] = []
    unsupported_features: list[dict] = []
    warnings: list[str] = []

    for view in semantic_model.get("views", []):
        view_name = view.get("name", "unknown")
        for field in view.get("fields", []):
            field_name = field.get("name", "unknown")
            object_id = f"{view_name}.{field_name}"
            item = DecisionItem(
                object_id=object_id,
                object_name=field.get("original_name", field_name),
                object_type="field",
                category=field.get("lookml_type", "dimension"),
                confidence=field.get("confidence", 1.0),
                reason=_build_decide_reason(field),
            )
            result = engine.process(item)

            if result.decision_log_entry:
                entry = dict(result.decision_log_entry)
                entry["assumptions"] = _build_decide_assumptions(field)
                decision_log.append(entry)
            if result.unsupported_feature_entry:
                unsupported_features.append(
                    dict(result.unsupported_feature_entry)
                )
            if result.warning:
                warnings.append(result.warning)

    # Emit UnsupportedFeatureEntry for Tableau analytics features
    raw_inv = state.get("raw_inventory", {})
    for ws in raw_inv.get("worksheets", []):
        for feature in ws.get("analytics_features", []):
            unsupported_features.append({
                "feature_type": f"tableau_{feature}",
                "source_object_id": ws.get("name", "unknown"),
                "reason": (
                    f"Worksheet '{ws.get('name', 'unknown')}' uses "
                    f"Tableau's built-in {feature} feature. This "
                    f"has no LookML equivalent and cannot be "
                    f"migrated automatically."
                ),
                "recommended_next_action": (
                    "Document as out-of-scope or implement "
                    "equivalent analytics in the target BI tool."
                ),
            })

    return {
        "decision_log": decision_log,
        "unsupported_features": unsupported_features,
        "warnings": {"decide": warnings},
    }


def run_generate_phase(state: dict[str, Any]) -> dict[str, Any]:
    """Generate phase: LLM-driven LookML generation.

    For each view in the semantic model:
    1. Run a ReAct loop allowing write/validate tool calls.
    2. Collect written artifacts via the closure dict.
    3. Append a ``ReasoningRecord`` per view.

    Returns:
        Partial state update with ``generated_artifacts`` and
        ``reasoning_log`` entries.
    """
    run_logger = state.get("config", {}).get("run_logger")
    t0 = time.perf_counter()
    if run_logger:
        run_logger.emit({"event": "phase_start", "phase": "generate"})

    _cfg = state.get("config", {})
    _provider = _cfg.get("llm_provider", "openai")
    _model = _cfg.get("llm_model") or _PROVIDER_DEFAULTS.get(
        _provider, "gpt-4.1")
    llm = _cfg.get("llm") or build_chat_model(
        provider=_provider, model_name=_model)
    semantic_model: dict[str, Any] = state.get("semantic_model", {})
    output_dir: str = state.get("output_dir", "/tmp/lookml_output")
    refinement_feedback: str = state.get("refinement_feedback", "")

    views: list[dict] = semantic_model.get("views", [])
    relationships: list[dict] = semantic_model.get("relationships", [])
    system_prompt = get_system_prompt("generate")
    artifacts: dict[str, str] = {}
    reasoning_log: list[dict] = []

    refinement_count = state.get("refinement_count", 0)
    logger.debug(
        "Starting generate phase with %d view(s)"
        " (refinement_count=%d, feedback=%s)",
        len(views), refinement_count, bool(refinement_feedback))
    for view_idx, view in enumerate(views):
        view_name = view.get("name", "unknown")
        logger.debug(
            "=== view %d/%d: '%s' ===",
            view_idx + 1, len(views), view_name)
        tools = get_generate_tools(artifacts)

        output_path = f"{output_dir}/{view_name}.view.lkml"

        feedback_section = ""
        if refinement_feedback:
            feedback_section = (
                f"\n\nRefinement feedback from validator:\n{refinement_feedback}"
            )

        is_derived_table = view.get("sql_table_name") is None
        custom_sql = view.get("_custom_sql")
        parent_view_name: str | None = None
        parent_hint_section = ""
        if custom_sql:
            parent_hint_section = (
                f"\n\nIMPORTANT: This is a custom SQL datasource. "
                f"Use a derived_table block with the following SQL:\n"
                f"  derived_table: {{\n"
                f"    sql: {custom_sql} ;;\n"
                f"  }}\n"
                f"Do NOT use sql_table_name."
            )
        elif is_derived_table:
            parent_view_name = _resolve_parent_view_name(
                view_name, views, relationships
            )
            if parent_view_name:
                parent_hint_section = (
                    f"\n\nIMPORTANT: This is a derived table view. "
                    f"The parent view name is '{parent_view_name}'. "
                    f"Use FROM ${{{parent_view_name}.SQL_TABLE_NAME}} "
                    f"in the derived_table SQL block."
                )

        user_msg = (
            f"Generate a LookML view file for view '{view_name}'.\n\n"
            f"REQUIRED ACTION: Call write_lookml_file with:\n"
            f"  path = \"{output_path}\"\n"
            f"  content = <the complete LookML view block>\n\n"
            f"Semantic model for this view:\n"
            + json.dumps(view, indent=2, default=str)
            + feedback_section
            + parent_hint_section
        )

        logger.debug("view='%s' — entering ReAct loop", view_name)
        react_result = _run_react_loop(
            llm=llm,
            tools=tools,
            system_prompt=system_prompt,
            user_message=user_msg,
            max_iterations=8,
            logger=run_logger,
            phase="generate",
            context=view_name,
        )
        logger.debug(
            "view='%s' — ReAct loop done (%d iters)",
            view_name, react_result['iterations'])

        # Deterministically inject set: blocks and drill_fields for hierarchies
        hierarchies = view.get("hierarchies", [])
        if hierarchies and output_path in artifacts:
            patched = _inject_hierarchy_lookml(
                artifacts[output_path], hierarchies)
            if patched != artifacts[output_path]:
                artifacts[output_path] = patched
                write_lookml_file(output_path, patched)

        # Deterministically inject correct custom SQL derived_table block
        if custom_sql and output_path in artifacts:
            patched = _fix_custom_sql_derived_table(
                artifacts[output_path], custom_sql
            )
            if patched != artifacts[output_path]:
                artifacts[output_path] = patched
                write_lookml_file(output_path, patched)

        # Deterministically fix derived-table FROM ${...}.SQL_TABLE_NAME
        if is_derived_table and parent_view_name and output_path in artifacts:
            patched = _fix_derived_table_source(
                artifacts[output_path], parent_view_name
            )
            if patched != artifacts[output_path]:
                artifacts[output_path] = patched
                write_lookml_file(output_path, patched)

        # Deterministically fix AGG(alias) → AGG(raw_col) AS alias
        if is_derived_table and output_path in artifacts:
            column_map = _resolve_derived_table_sql_columns(view)
            if column_map:
                patched = _fix_derived_table_sql_body(
                    artifacts[output_path], column_map
                )
                if patched != artifacts[output_path]:
                    artifacts[output_path] = patched
                    write_lookml_file(output_path, patched)

        # Deterministically inject any fields the LLM omitted
        if output_path in artifacts:
            view_fields = view.get("fields", [])
            patched = _inject_missing_fields(
                artifacts[output_path], view_fields
            )
            if patched != artifacts[output_path]:
                artifacts[output_path] = patched
                write_lookml_file(output_path, patched)

        llm_reasoning = react_result.get("reasoning_texts", [])
        gen_chain = llm_reasoning or [
            f"Ran ReAct loop for view '{view_name}'.",
        ]
        gen_chain.append(
            f"Artifacts written: {list(artifacts.keys())}."
        )

        record = create_reasoning_record(
            phase="generate",
            decision=f"LookML generation for view '{view_name}'",
            reasoning_chain=gen_chain,
            alternatives_considered=[],
            confidence=0.85,
            token_usage=react_result["token_usage"],
        )
        reasoning_log.append(dict(record))

    view_names = [v.get("name", "unknown") for v in views]
    model_content = render_model_content(
        view_names, relationships, "YOUR_CONNECTION_NAME"
    )
    model_path = f"{output_dir}/migrated.model.lkml"
    artifacts[model_path] = model_content

    # --- Dashboard generation: baseline + LLM enrichment ---
    normalized_model_json: str = state.get("normalized_model", "")
    if normalized_model_json:
        try:
            normalized_wb = NormalizedSemanticLayer.model_validate_json(
                normalized_model_json
            )
        except Exception:
            normalized_wb = None

        if normalized_wb is not None and normalized_wb.dashboards:
            baseline_dir = Path(output_dir) / "_working" / \
                "dashboards_baseline"
            baseline_dir.mkdir(parents=True, exist_ok=True)
            dashboards_dir = Path(output_dir) / "lookml" / "dashboards"
            dashboards_dir.mkdir(parents=True, exist_ok=True)

            dashboard_system_prompt = get_system_prompt("generate_dashboard")
            refinement_count: int = state.get("refinement_count", 0)
            prior_artifacts: dict[str, str] = state.get(
                "generated_artifacts", {})

            for db in normalized_wb.dashboards:
                final_path = str(
                    dashboards_dir / f"{db.name}.dashboard.lkml"
                )
                # Skip re-enrichment on retry if artifact already exists from prior pass
                if refinement_count > 0 and final_path in prior_artifacts:
                    logger.debug(
                        "dashboard='%s' — skipping re-enrichment on retry "
                        "(artifact preserved from first pass)",
                        db.name,
                    )
                    artifacts[final_path] = prior_artifacts[final_path]
                    continue

                # 1. Deterministic baseline
                db_artifact = render_dashboard(
                    db,
                    list(normalized_wb.worksheets),
                    list(normalized_wb.datasources),
                )
                baseline_content = db_artifact.content

                # 2. Write baseline to _working/ (not in generated_artifacts)
                baseline_path = baseline_dir / f"{db.name}.dashboard.lkml"
                baseline_path.write_text(baseline_content, encoding="utf-8")
                logger.debug(
                    "dashboard='%s' — baseline written to %s",
                    db.name, baseline_path,
                )

                # 3. LLM enrichment via ReAct loop
                db_user_msg = (
                    f"Enrich the dashboard LookML for dashboard '{db.name}'.\n\n"
                    f"REQUIRED ACTION: Call write_lookml_file with:\n"
                    f"  path = \"{final_path}\"\n"
                    f"  content = <the enriched dashboard LookML>\n\n"
                    f"Baseline dashboard content:\n{baseline_content}\n\n"
                    f"Semantic model context (views and fields):\n"
                    + json.dumps(
                        {"views": views[:5]},  # trim to avoid token overflow
                        indent=2, default=str,
                    )
                )

                logger.debug(
                    "dashboard='%s' — entering enrichment ReAct loop", db.name
                )
                try:
                    db_react_result = _run_react_loop(
                        llm=llm,
                        tools=get_generate_tools(artifacts),
                        system_prompt=dashboard_system_prompt,
                        user_message=db_user_msg,
                        max_iterations=6,
                        logger=run_logger,
                        phase="generate",
                        context=db.name,
                    )
                    enrichment_succeeded = final_path in artifacts
                    logger.debug(
                        "dashboard='%s' — enrichment done (enriched=%s)",
                        db.name, enrichment_succeeded,
                    )
                except Exception as exc:
                    logger.warning(
                        "dashboard='%s' — enrichment failed (%s), using baseline",
                        db.name, exc,
                    )
                    db_react_result = {
                        "reasoning_texts": [f"Enrichment failed: {exc}"],
                        "token_usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
                        "iterations": 0,
                    }
                    enrichment_succeeded = False

                # 4. Fallback to baseline if LLM wrote nothing
                if not enrichment_succeeded:
                    artifacts[final_path] = baseline_content
                    write_lookml_file(final_path, baseline_content)
                    logger.debug(
                        "dashboard='%s' — fell back to baseline", db.name
                    )

                # 5. Append reasoning record
                db_reasoning = db_react_result.get("reasoning_texts", [])
                db_chain = db_reasoning or [
                    f"Dashboard enrichment for '{db.name}'.",
                ]
                if db_artifact.warnings:
                    db_chain.append(
                        "Renderer warnings: " + "; ".join(db_artifact.warnings)
                    )
                db_record = create_reasoning_record(
                    phase="generate",
                    decision=f"dashboard LookML generation for '{db.name}'",
                    reasoning_chain=db_chain,
                    alternatives_considered=[],
                    confidence=0.80,
                    token_usage=db_react_result["token_usage"],
                )
                reasoning_log.append(dict(db_record))

    duration_ms = int((time.perf_counter() - t0) * 1000)
    if run_logger:
        run_logger.emit({
            "event": "phase_end",
            "phase": "generate",
            "duration_ms": duration_ms,
        })
    return {
        "generated_artifacts": artifacts,
        "migration_plan": {"views_generated": len(views)},
        "reasoning_log": reasoning_log,
    }


def run_validate_phase(state: dict[str, Any]) -> dict[str, Any]:
    """Validate phase: check generated LookML for syntax errors.

    Validates each artifact in ``generated_artifacts`` using
    ``validate_lookml_syntax``. Sets ``needs_refinement`` and
    ``refinement_feedback`` accordingly, and increments ``refinement_count``
    if issues are found.

    Returns:
        Partial state update with ``validation_results``, ``needs_refinement``,
        ``refinement_feedback``, and ``refinement_count``.
    """
    run_logger = state.get("config", {}).get("run_logger")
    t0 = time.perf_counter()
    if run_logger:
        run_logger.emit({"event": "phase_start", "phase": "validate"})

    artifacts: dict[str, str] = state.get("generated_artifacts", {})
    current_count: int = state.get("refinement_count", 0)
    logger.debug(
        "Starting validate phase. %d artifact(s), "
        "refinement_count=%d", len(artifacts), current_count)

    results = []
    all_errors: list[str] = []

    for filename, content in artifacts.items():
        check = validate_lookml_syntax(content)
        results.append({"file": filename, **check})
        if not check["valid"]:
            for err in check.get("errors", []):
                all_errors.append(f"{filename}: {err}")

    needs_refinement = len(all_errors) > 0
    feedback = "\n".join(all_errors) if all_errors else ""
    new_count = (current_count + 1) if needs_refinement else current_count
    logger.debug(
        "errors=%d, needs_refinement=%s, new_count=%d",
        len(all_errors), needs_refinement, new_count)
    if all_errors:
        for e in all_errors:
            logger.debug("  ERR: %s", e[:200])

    duration_ms = int((time.perf_counter() - t0) * 1000)
    if run_logger:
        run_logger.emit({
            "event": "phase_end",
            "phase": "validate",
            "duration_ms": duration_ms,
            "files_checked": len(artifacts),
            "errors_found": len(all_errors),
        })
    checks = [
        _ValidationResult(
            name=f"lkml_syntax:{r['file']}",
            status="pass" if r.get("valid") else "fail",
            details=r["file"] + (
                ": " + "; ".join(r.get("errors", [])
                                 ) if not r.get("valid") else ""
            ),
        )
        for r in results
    ]
    phase_report = ValidationReport(passed=not needs_refinement, checks=checks)
    output_dir = state.get("output_dir", "")
    if output_dir:
        try:
            _write_validation_report(Path(output_dir), phase_report)
        except OSError as exc:
            logging.getLogger(__name__).warning(
                "Could not write validation_report.md: %s", exc
            )

    return {
        "validation_results": results,
        "needs_refinement": needs_refinement,
        "refinement_feedback": feedback,
        "refinement_count": new_count,
    }
