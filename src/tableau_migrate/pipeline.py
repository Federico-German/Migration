"""Single execution entry point for the migration pipeline.

Both the CLI and the API call run_pipeline() — this is the only place
that builds initial_state, invokes the graph, writes status markers,
and emits events.
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any, Optional

from tableau_migrate.agent.graph import build_graph
from tableau_migrate.agent.logging import RunLogger
from tableau_migrate.review.summary import build_review_summary
from tableau_migrate.decisions.engine import (
    MigrationDecisionLogEntry,
    UnsupportedFeatureEntry,
)
from tableau_migrate.reporting.writers import (
    MigrationRunResult,
    write_run_artifacts,
)

EVENTS_FILE = "events.jsonl"

# Keys in MigrationState that use append-only reducers.
# These must be extended, not overwritten, when merging
# streamed node outputs into the accumulated final_state.
_APPEND_KEYS = frozenset({
    "reasoning_log",
    "decision_log",
    "unsupported_features",
    "messages",
})


def _write_event(events_path: Path, event: dict[str, Any]) -> None:
    """Append one event as a JSON line to events.jsonl."""
    with events_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, default=str) + "\n")


def _merge_node_output(
    state: dict[str, Any],
    node_output: dict[str, Any],
) -> None:
    """Merge a single node's output into accumulated state.

    Keys listed in ``_APPEND_KEYS`` are extended (append-only
    semantics matching the LangGraph reducers defined in
    ``MigrationState``). All other keys are overwritten.
    """
    for key, value in node_output.items():
        if key in _APPEND_KEYS and isinstance(value, list):
            state.setdefault(key, []).extend(value)
        else:
            state[key] = value


def _sum_tokens(reasoning_log: list[dict[str, Any]]) -> int:
    """Sum total_tokens from all reasoning log entries."""
    total = 0
    for record in reasoning_log:
        usage = record.get("token_usage") or {}
        total += usage.get("total_tokens", 0)
    return total


def _extract_lkml_artifacts(
    generated_artifacts: dict[str, Any],
    output_dir: Path,
) -> dict[str, str]:
    """Convert generated_artifacts (abs-path keys) to filename→content."""
    result: dict[str, str] = {}
    for abs_path, content in generated_artifacts.items():
        p = Path(abs_path)
        if p.suffix == ".lkml" and isinstance(content, str):
            try:
                rel = p.relative_to(output_dir)
                result[str(rel)] = content
            except ValueError:
                result[p.name] = content
    return result


def build_result(
    final_state: dict[str, Any],
    output_dir: Path,
) -> MigrationRunResult:
    """Construct a MigrationRunResult from the final graph state.

    Maps state fields to MigrationRunResult attributes so that
    write_run_artifacts can produce all required output files.

    Args:
        final_state: The dict returned by graph.invoke or accumulated from
            graph.stream.
        output_dir: Destination directory for artifact writing.

    Returns:
        A MigrationRunResult ready for write_run_artifacts.
    """
    semantic_model = final_state.get("semantic_model") or {}
    views = semantic_model.get("views", [])
    all_fields = [
        f for view in views for f in view.get("fields", [])
    ]
    field_mappings = [
        {
            "tableau_name": f.get("original_name", ""),
            "normalized_name": f.get("name", ""),
            "target_lookml_object": f.get("lookml_type", ""),
            "classification": f.get("lookml_type", ""),
            "confidence": f.get("confidence", 0.0),
            "status": (
                "unsupported"
                if f.get("lookml_type") == "unsupported"
                else "mapped"
            ),
        }
        for f in all_fields
    ]
    return MigrationRunResult(
        output_dir=output_dir,
        field_mappings=field_mappings,
        decision_log=[
            MigrationDecisionLogEntry(**e)
            for e in final_state.get("decision_log", [])
        ],
        unsupported_features=[
            UnsupportedFeatureEntry(**e)
            for e in final_state.get("unsupported_features", [])
        ],
        inventory_json=json.dumps(
            final_state.get("raw_inventory") or {}
        ),
        normalized_model_json=(
            json.dumps(semantic_model, indent=2)
            if semantic_model.get("views")
            else (final_state.get("normalized_model") or "")
        ),
        semantic_graph_json=(
            final_state.get("semantic_graph_json") or ""
        ),
        reasoning_log_json=json.dumps(
            final_state.get("reasoning_log") or [], indent=2
        ),
        lkml_artifacts=_extract_lkml_artifacts(
            final_state.get("generated_artifacts") or {},
            output_dir,
        ),
    )


def _build_initial_state(
    input_path: Path,
    output_dir: Path,
    run_id: str,
    mode: str,
    stop_after: Optional[str],
    run_logger: RunLogger,
    extra_config: Optional[dict[str, Any]],
) -> dict[str, Any]:
    """Build the initial graph state dict."""
    config: dict[str, Any] = {
        "run_logger": run_logger,
        "run_id": run_id,
    }
    if stop_after is not None:
        config["stop_after"] = stop_after
    if extra_config:
        config.update(extra_config)

    return {
        "input_path": str(input_path),
        "output_dir": str(output_dir),
        "mode": mode,
        "config": config,
        "raw_inventory": {},
        "normalized_model": "",
        "semantic_graph_json": "",
        "semantic_model": {},
        "reasoning_log": [],
        "generated_artifacts": {},
        "migration_plan": {},
        "validation_results": [],
        "needs_refinement": False,
        "refinement_feedback": "",
        "refinement_count": 0,
        "decision_log": [],
        "unsupported_features": [],
        "pending_human_decisions": [],
        "human_responses": [],
        "messages": [],
    }


def run_pipeline(
    input_path: Path,
    output_dir: Path,
    run_id: Optional[str] = None,
    mode: str = "auto",
    stop_after: Optional[str] = None,
    extra_config: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Execute the migration pipeline.

    This is the single authoritative entry point for running the pipeline.
    Both the CLI and the API call this function.

    Args:
        input_path: Path to a .twb/.twbx/.tds/.tdsx file or a folder
            containing Tableau files. Passed directly as state["input_path"];
            the ingest phase resolves files via scan_input_folder when a
            directory is supplied.
        output_dir: Directory where all run artifacts are written.
        run_id: Optional run identifier. A UUID4 is generated if not supplied.
        mode: Execution mode — "auto" or "assisted".
        stop_after: If set (e.g. "analyze"), injects into state["config"] so
            the graph stops early. Used by the CLI analyze command.
        extra_config: Optional extra keys merged into state["config"].

    Returns:
        The accumulated final_state dict from all streamed graph nodes.

    Raises:
        Any exception raised by the graph during execution (re-raised after
        writing the .failed marker).
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if run_id is None:
        run_id = str(uuid.uuid4())

    events_path = output_dir / EVENTS_FILE
    run_logger = RunLogger(run_id=run_id, output_dir=output_dir)

    _write_event(events_path, {"type": "run_start", "run_id": run_id})
    run_logger.emit({"event": "run_start", "run_id": run_id})

    (output_dir / ".running").touch()

    t_start = time.perf_counter()
    final_state: dict[str, Any] = _build_initial_state(
        input_path=input_path,
        output_dir=output_dir,
        run_id=run_id,
        mode=mode,
        stop_after=stop_after,
        run_logger=run_logger,
        extra_config=extra_config,
    )

    try:
        graph = build_graph()
        for chunk in graph.stream(final_state):
            for node_name, node_output in chunk.items():
                if isinstance(node_output, dict):
                    _merge_node_output(final_state, node_output)
                _write_event(
                    events_path,
                    {"type": "node", "node": node_name, "data": node_output},
                )
                run_logger.emit(
                    {"event": "node", "node": node_name}
                )

        review_summary = build_review_summary(output_dir)
        _write_event(events_path, {"type": "done",
                     "review_summary": review_summary})
        write_run_artifacts(build_result(final_state, output_dir))

        (output_dir / ".running").unlink(missing_ok=True)
        (output_dir / ".complete").touch()

    except Exception:
        (output_dir / ".running").unlink(missing_ok=True)
        (output_dir / ".failed").touch()
        _write_event(events_path, {"type": "run_end", "status": "failed"})
        duration_ms = int((time.perf_counter() - t_start) * 1000)
        run_logger.emit({
            "event": "run_end",
            "status": "failed",
            "duration_ms": duration_ms,
        })
        raise

    duration_ms = int((time.perf_counter() - t_start) * 1000)
    _write_event(
        events_path,
        {
            "type": "run_end",
            "status": "complete",
            "duration_ms": duration_ms,
        },
    )
    run_logger.emit({
        "event": "run_end",
        "status": "complete",
        "duration_ms": duration_ms,
        "total_tokens": _sum_tokens(
            final_state.get("reasoning_log", [])
        ),
        "needs_refinement": final_state.get("needs_refinement", False),
        "refinement_count": final_state.get("refinement_count", 0),
    })

    return final_state
