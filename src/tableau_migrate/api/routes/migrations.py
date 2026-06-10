"""Routes: POST/GET /api/migrations."""
from __future__ import annotations
from fastapi.responses import JSONResponse
from fastapi import (
    APIRouter,
    BackgroundTasks,
    HTTPException,
    Request,
    UploadFile,
)

import asyncio
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

EVENTS_FILE = "events.jsonl"


router = APIRouter()

_ALLOWED_WORKBOOK_EXTENSIONS = {".twb", ".twbx"}
_ALLOWED_DATASOURCE_EXTENSIONS = {".tds", ".tdsx"}
_ALLOWED_EXTENSIONS = _ALLOWED_WORKBOOK_EXTENSIONS | _ALLOWED_DATASOURCE_EXTENSIONS


def _run_status(run_dir: Path) -> str:
    if (run_dir / ".complete").exists():
        return "complete"
    if (run_dir / ".failed").exists():
        return "failed"
    if (run_dir / ".paused").exists():
        return "paused"
    if (run_dir / ".running").exists():
        return "running"
    if (run_dir / "semantic_graph.json").exists():
        return "complete"
    return "unknown"


def _run_summary(run_dir: Path) -> dict[str, Any]:
    mtime = run_dir.stat().st_mtime
    created_at = datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()
    return {
        "id": run_dir.name,
        "status": _run_status(run_dir),
        "created_at": created_at,
    }


@router.get("/migrations")
def list_migrations(request: Request) -> list[dict[str, Any]]:
    output_root = Path(request.app.state.output_root)
    if not output_root.exists():
        return []
    runs = [
        _run_summary(d)
        for d in sorted(output_root.iterdir())
        if d.is_dir()
    ]
    return runs


async def _start_migration_background(
    run_dir: Path,
    config: dict[str, Any],
) -> None:
    """Spawn the LangGraph pipeline in a background thread."""
    from tableau_migrate.agent.graph import build_graph

    input_dir = run_dir / "input"
    input_path = input_dir
    (run_dir / ".running").touch()

    initial_state: dict[str, Any] = {
        "input_path": str(input_path),
        "output_dir": str(run_dir),
        "mode": config.get("mode", "auto"),
        "config": {},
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

    events_path = run_dir / EVENTS_FILE

    def _write_event(event: dict) -> None:
        with events_path.open("a") as fh:
            fh.write(json.dumps(event) + "\n")

    _write_event({"type": "log", "message": "Pipeline starting..."})

    def _run() -> dict[str, Any]:
        final_state: dict[str, Any] = dict(initial_state)
        try:
            for chunk in graph.stream(initial_state):
                for node_name, node_output in chunk.items():
                    if isinstance(node_output, dict):
                        final_state.update(node_output)
                    _write_event(
                        {"type": "node", "node": node_name,
                         "data": node_output}
                    )
        except Exception as exc:
            _write_event({"type": "error", "message": str(exc)})
            raise
        finally:
            _write_event({"type": "done"})
        return final_state

    try:
        graph = build_graph()
        final_state = await asyncio.to_thread(_run)

        from tableau_migrate.cli import build_result
        from tableau_migrate.reporting.writers import write_run_artifacts

        write_run_artifacts(build_result(final_state, run_dir))

        (run_dir / ".running").unlink(missing_ok=True)
        (run_dir / ".complete").touch()
    except Exception:
        (run_dir / ".running").unlink(missing_ok=True)
        (run_dir / ".failed").touch()


@router.post("/migrations", status_code=201)
async def upload_migration(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile,
    datasource_file: UploadFile | None = None,
    config: str = "",
) -> JSONResponse:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in _ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Invalid file type '{suffix}'. "
                "Only .twb, .twbx, .tds, and .tdsx files are accepted."
            ),
        )

    run_id = str(uuid.uuid4())
    output_root = Path(request.app.state.output_root)
    run_dir = output_root / run_id
    input_dir = run_dir / "input"
    input_dir.mkdir(parents=True, exist_ok=True)

    dest = input_dir / \
        (Path(file.filename).name if file.filename else f"workbook{suffix}")
    contents = await file.read()
    dest.write_bytes(contents)

    if datasource_file and datasource_file.filename:
        ds_suffix = Path(datasource_file.filename).suffix.lower()
        if ds_suffix in _ALLOWED_DATASOURCE_EXTENSIONS:
            ds_dest = input_dir / Path(datasource_file.filename).name
            ds_contents = await datasource_file.read()
            ds_dest.write_bytes(ds_contents)

    try:
        config_data: dict[str, Any] = json.loads(config) if config else {}
    except json.JSONDecodeError:
        config_data = {}

    background_tasks.add_task(
        _start_migration_background, run_dir, config_data
    )

    return JSONResponse(
        content={"id": run_id, "status": "running"},
        status_code=201,
    )
