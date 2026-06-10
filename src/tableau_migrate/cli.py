"""tableau-migrate CLI: analyze, migrate, and validate subcommands."""
from __future__ import annotations

import json
import logging
import time
import uuid
import webbrowser
from pathlib import Path
from typing import Any, Optional

import typer
import uvicorn
import yaml
from dotenv import load_dotenv

from tableau_migrate.agent.graph import build_graph
from tableau_migrate.agent.logging import RunLogger
from tableau_migrate.decisions.engine import MigrationDecisionLogEntry, UnsupportedFeatureEntry
from tableau_migrate.reporting.writers import (
    MigrationRunResult,
    write_run_artifacts,
)
from tableau_migrate.validation.runner import run_validation

load_dotenv()


EXIT_SUCCESS = 0
EXIT_PAUSED_FOR_DECISION = 2
EXIT_CONFIG_ERROR = 3
EXIT_INGESTION_ERROR = 4
EXIT_VALIDATION_FAILURE = 5

_SUPPORTED_TARGETS = {"lookml"}

app = typer.Typer(
    name="tableau-migrate",
    help="Migrate Tableau workbooks to LookML.",
    no_args_is_help=True,
)


def _load_config(config_path: Optional[Path]) -> dict:
    if config_path is None or not config_path.exists():
        return {}
    with config_path.open() as f:
        return yaml.safe_load(f) or {}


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
        final_state: The dict returned by graph.invoke.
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


@app.command()
def analyze(
    input_file: Path = typer.Argument(..., help="Path to .twb or .twbx"),
    output: Path = typer.Option(..., "--output", "-o"),
    config: Optional[Path] = typer.Option(None, "--config"),
    debug: bool = typer.Option(False, "--debug",
                               help="Enable verbose debug logging"),
) -> None:
    """Run ingestion, inventory, normalization, and graph stages only."""
    if debug:
        logging.basicConfig(
            level=logging.DEBUG,
            format="%(name)s %(message)s",
        )
        logging.getLogger("tableau_migrate.agent").setLevel(
            logging.DEBUG)
    output.mkdir(parents=True, exist_ok=True)
    cfg = _load_config(config)  # noqa: F841

    initial_state: dict[str, Any] = {
        "input_path": str(input_file),
        "output_dir": str(output),
        "mode": "auto",
        "config": {"stop_after": "analyze"},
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

    try:
        graph = build_graph()
        final_state = graph.invoke(initial_state)
        write_run_artifacts(build_result(final_state, output))
    except Exception as exc:
        typer.echo(f"Error during analysis: {exc}", err=True)
        raise typer.Exit(code=EXIT_INGESTION_ERROR)


_SUPPORTED_INPUT_MODES = {"offline", "live", "both"}
_SUPPORTED_EXEC_MODES = {"auto", "assisted"}


def _sum_tokens(reasoning_log: list[dict[str, Any]]) -> int:
    """Sum total_tokens from all reasoning log entries."""
    total = 0
    for record in reasoning_log:
        usage = record.get("token_usage") or {}
        total += usage.get("total_tokens", 0)
    return total


def _emit_run_end(
    logger: RunLogger,
    final_state: dict[str, Any],
    t_start: float,
) -> None:
    """Emit run_end event with summary data from final_state."""
    duration_ms = int((time.perf_counter() - t_start) * 1000)
    logger.emit({
        "event": "run_end",
        "duration_ms": duration_ms,
        "total_tokens": _sum_tokens(
            final_state.get("reasoning_log", [])
        ),
        "needs_refinement": final_state.get("needs_refinement", False),
        "refinement_count": final_state.get("refinement_count", 0),
        "validation_results": final_state.get("validation_results", []),
        "artifacts_written": list(
            (final_state.get("generated_artifacts") or {}).keys()
        ),
    })


@app.command()
def migrate(
    input_file: Optional[Path] = typer.Argument(
        None, help="Path to .twb or .twbx"),
    target: str = typer.Option("lookml", "--target"),
    mode: str = typer.Option("auto", "--mode", help="auto or assisted"),
    input_mode: str = typer.Option("offline", "--input-mode",
                                   help="offline, live, or both"),
    server: Optional[str] = typer.Option(None, "--server",
                                         help="Tableau Server URL (live/both)"),
    site: Optional[str] = typer.Option(None, "--site",
                                       help="Tableau site name (live/both)"),
    pat_name: Optional[str] = typer.Option(None, "--pat-name",
                                           help="PAT name (live/both)"),
    pat_value: Optional[str] = typer.Option(None, "--pat-value",
                                            help="PAT value (live/both)"),
    output: Path = typer.Option(..., "--output", "-o"),
    config: Optional[Path] = typer.Option(None, "--config"),
    debug: bool = typer.Option(False, "--debug",
                               help="Enable verbose debug logging"),
) -> None:
    """Run the full migration pipeline."""
    if debug:
        logging.basicConfig(
            level=logging.DEBUG,
            format="%(name)s %(message)s",
        )
        logging.getLogger("tableau_migrate.agent").setLevel(
            logging.DEBUG)

    if target not in _SUPPORTED_TARGETS:
        typer.echo(
            f"Unsupported target '{target}'. "
            f"Supported: {', '.join(sorted(_SUPPORTED_TARGETS))}",
            err=True,
        )
        raise typer.Exit(code=EXIT_CONFIG_ERROR)

    if input_mode not in _SUPPORTED_INPUT_MODES:
        typer.echo(
            f"Unsupported --input-mode '{input_mode}'. "
            f"Supported: {', '.join(sorted(_SUPPORTED_INPUT_MODES))}",
            err=True,
        )
        raise typer.Exit(code=EXIT_CONFIG_ERROR)

    if mode not in _SUPPORTED_EXEC_MODES:
        typer.echo(
            f"Unsupported --mode '{mode}'. "
            f"Supported: {', '.join(sorted(_SUPPORTED_EXEC_MODES))}",
            err=True,
        )
        raise typer.Exit(code=EXIT_CONFIG_ERROR)

    if input_mode in ("live", "both") and not server:
        typer.echo(
            "--server is required for --input-mode live or both.", err=True
        )
        raise typer.Exit(code=EXIT_CONFIG_ERROR)

    output.mkdir(parents=True, exist_ok=True)
    cfg = _load_config(config)

    effective_input_path = input_file
    if input_mode == "offline" and effective_input_path is None:
        typer.echo("An input file is required for offline mode.", err=True)
        raise typer.Exit(code=EXIT_CONFIG_ERROR)

    run_id = str(uuid.uuid4())
    run_logger = RunLogger(run_id=run_id, output_dir=output)
    t_start = time.perf_counter()
    run_logger.emit({
        "event": "run_start",
        "input_path": str(effective_input_path),
        "output_dir": str(output),
        "mode": mode,
    })

    graph = build_graph()
    initial_state: dict[str, Any] = {
        "input_path": str(effective_input_path or ""),
        "output_dir": str(output),
        "mode": cfg.get("mode", mode),
        "config": {"run_logger": run_logger},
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

    try:
        final_state = graph.invoke(initial_state)
    except Exception as exc:
        _emit_run_end(run_logger, {}, t_start)
        typer.echo(f"Migration failed: {exc}", err=True)
        raise typer.Exit(code=EXIT_INGESTION_ERROR)

    write_run_artifacts(build_result(final_state, output))
    _emit_run_end(run_logger, final_state, t_start)


@app.command()
def validate(
    output_dir: Path = typer.Argument(..., help="Output dir to validate"),
) -> None:
    """Validate a migration output directory."""
    report = run_validation(output_dir)
    if report.passed:
        typer.echo("Validation passed.")
    else:
        typer.echo("Validation FAILED. See reports/validation_report.md.")
        raise typer.Exit(code=EXIT_VALIDATION_FAILURE)


@app.command()
def serve(
    output_dir: Path = typer.Option(
        ..., "--output-dir", help="Directory containing migration run outputs"
    ),
    port: int = typer.Option(8000, "--port", help="Port to listen on"),
    open_browser: bool = typer.Option(
        False, "--open", help="Open browser on startup"
    ),
) -> None:
    """Start the FastAPI + UI server."""
    if not output_dir.exists():
        typer.echo(
            f"Error: output directory '{output_dir}' does not exist.",
            err=True,
        )
        raise typer.Exit(code=EXIT_CONFIG_ERROR)

    from tableau_migrate.api.server import create_app

    api_app = create_app(output_root=str(output_dir))

    if open_browser:
        webbrowser.open(f"http://localhost:{port}")

    uvicorn.run(api_app, host="0.0.0.0", port=port)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
