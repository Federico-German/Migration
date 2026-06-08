"""Routes: PUT /api/migrations/{id}/fields/{field_name}."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

router = APIRouter()


class FieldUpdateRequest(BaseModel):
    lookml_type: str


def _run_dir(request: Request, run_id: str) -> Path:
    p = Path(request.app.state.output_root) / run_id
    if not p.exists():
        raise HTTPException(
            status_code=404, detail=f"Run '{run_id}' not found"
        )
    return p


@router.put("/migrations/{run_id}/fields/{field_name}")
def update_field(
    run_id: str,
    field_name: str,
    body: FieldUpdateRequest,
    request: Request,
) -> Any:
    run = _run_dir(request, run_id)
    model_file = run / "normalized_semantic_model.json"
    if not model_file.exists():
        raise HTTPException(status_code=404, detail="Model not found")

    model: dict[str, Any] = json.loads(model_file.read_text())

    updated_field = None
    for view in model.get("views", []):
        for field in view.get("fields", []):
            if field.get("name") == field_name:
                field["lookml_type"] = body.lookml_type
                updated_field = field
                break
        if updated_field is not None:
            break

    if updated_field is None:
        raise HTTPException(
            status_code=404,
            detail=f"Field '{field_name}' not found",
        )

    model_file.write_text(json.dumps(model, indent=2))
    return updated_field
