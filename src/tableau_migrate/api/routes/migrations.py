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

from tableau_migrate.pipeline import run_pipeline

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


def _workbook_name(run_dir: Path) -> str | None:
    input_dir = run_dir / "input"
    if not input_dir.is_dir():
        return None
    for ext in (".twb", ".twbx"):
        for f in input_dir.iterdir():
            if f.suffix.lower() == ext:
                return f.stem
    return None


def _run_summary(run_dir: Path) -> dict[str, Any]:
    mtime = run_dir.stat().st_mtime
    created_at = datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()
    return {
        "id": run_dir.name,
        "status": _run_status(run_dir),
        "created_at": created_at,
        "workbook_name": _workbook_name(run_dir),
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


async def _run_pipeline_background(
    run_dir: Path,
    run_id: str,
    config: dict[str, Any],
) -> None:
    """Run the migration pipeline in a background thread."""
    input_dir = run_dir / "input"
    llm_cfg = config.get("llm", {})
    await asyncio.to_thread(
        run_pipeline,
        input_path=input_dir,
        output_dir=run_dir,
        run_id=run_id,
        mode=config.get("mode", "auto"),
        extra_config={
            "llm_provider": llm_cfg.get("provider", "openai"),
            "llm_model": llm_cfg.get("model") or None,
        },
    )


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
        request_config: dict[str, Any] = json.loads(config) if config else {}
    except json.JSONDecodeError:
        request_config = {}

    server_config: dict[str, Any] = getattr(
        request.app.state, "server_config", {})
    config_data: dict[str, Any] = {**server_config, **request_config}
    if "llm" in server_config or "llm" in request_config:
        config_data["llm"] = {
            **server_config.get("llm", {}),
            **request_config.get("llm", {}),
        }

    background_tasks.add_task(
        _run_pipeline_background, run_dir, run_id, config_data
    )

    return JSONResponse(
        content={"id": run_id, "status": "running"},
        status_code=201,
    )
