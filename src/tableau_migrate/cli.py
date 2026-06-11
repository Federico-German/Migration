"""tableau-migrate CLI: analyze, migrate, and validate subcommands."""
from __future__ import annotations

import logging
import webbrowser
from pathlib import Path
from typing import Optional

import typer
import uvicorn
import yaml
from dotenv import load_dotenv

from tableau_migrate.config import load_config as _parse_config
from tableau_migrate.pipeline import run_pipeline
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
    _load_config(config)  # noqa: F841
    try:
        run_pipeline(
            input_path=input_file,
            output_dir=output,
            stop_after="analyze",
        )
    except Exception as exc:
        typer.echo(f"Error during analysis: {exc}", err=True)
        raise typer.Exit(code=EXIT_INGESTION_ERROR)


_SUPPORTED_INPUT_MODES = {"offline", "live", "both"}
_SUPPORTED_EXEC_MODES = {"auto", "assisted"}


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

    raw_cfg = _load_config(config)
    parsed_cfg = _parse_config(config)

    effective_input_path = input_file
    if input_mode == "offline" and effective_input_path is None:
        typer.echo("An input file is required for offline mode.", err=True)
        raise typer.Exit(code=EXIT_CONFIG_ERROR)

    try:
        run_pipeline(
            input_path=effective_input_path or output,
            output_dir=output,
            mode=raw_cfg.get("mode", mode),
            extra_config={
                "llm_provider": parsed_cfg.llm.provider,
                "llm_model": parsed_cfg.llm.model,
            },
        )
    except Exception as exc:
        typer.echo(f"Migration failed: {exc}", err=True)
        raise typer.Exit(code=EXIT_INGESTION_ERROR)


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
    config: Optional[Path] = typer.Option(
        None, "--config", help="Path to config.yaml for server-wide defaults"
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

    server_config = _load_config(config) if config else {}
    api_app = create_app(output_root=str(output_dir),
                         server_config=server_config)

    if open_browser:
        webbrowser.open(f"http://localhost:{port}")

    uvicorn.run(api_app, host="0.0.0.0", port=port)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
