"""Routes: POST /api/migrations/{id}/decisions."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

router = APIRouter()


class DecisionRequest(BaseModel):
    field: str
    decision: str
    reason: str = ""


def _run_dir(request: Request, run_id: str) -> Path:
    p = Path(request.app.state.output_root) / run_id
    if not p.exists():
        raise HTTPException(
            status_code=404, detail=f"Run '{run_id}' not found"
        )
    return p


@router.post("/migrations/{run_id}/decisions")
def submit_decision(
    run_id: str,
    body: DecisionRequest,
    request: Request,
) -> dict[str, Any]:
    run = _run_dir(request, run_id)
    queue_file = run / "human_decisions.json"

    existing: list[dict[str, Any]] = []
    if queue_file.exists():
        try:
            existing = json.loads(queue_file.read_text())
        except json.JSONDecodeError:
            existing = []

    existing.append(body.model_dump())
    queue_file.write_text(json.dumps(existing, indent=2))

    return {"status": "accepted", "run_id": run_id, **body.model_dump()}
