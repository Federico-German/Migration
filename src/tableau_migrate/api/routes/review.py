"""Routes for the interactive review workflow."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from tableau_migrate.review.overrides import apply_overrides, save_override, load_overrides
from tableau_migrate.review.schemas import FieldOverrideEntry
from tableau_migrate.review.summary import build_review_summary

router = APIRouter()


def _run_dir(request: Request, run_id: str) -> Path:
    p = Path(request.app.state.output_root) / run_id
    if not p.exists():
        raise HTTPException(
            status_code=404, detail=f"Run '{run_id}' not found")
    return p


def _load_model(run_dir: Path) -> dict[str, Any]:
    model_file = run_dir / "normalized_semantic_model.json"
    if not model_file.exists():
        raise HTTPException(status_code=404, detail="Semantic model not found")
    return json.loads(model_file.read_text())


def _find_field(
    model: dict[str, Any], view_name: str, field_name: str
) -> tuple[dict[str, Any], dict[str, Any]] | tuple[None, None]:
    """Return (view_dict, field_dict) or (None, None) if not found."""
    for view in model.get("views", []):
        if view.get("name") == view_name:
            for field in view.get("fields", []):
                if field.get("name") == field_name:
                    return view, field
    return None, None


def _parse_field_name(qualified: str) -> tuple[str, str]:
    """Split 'view.field' into (view, field). Handles un-qualified names."""
    if "." in qualified:
        view, field = qualified.split(".", 1)
        return view, field
    return "", qualified


def _extract_current_lookml(run_dir: Path, view_name: str, field_name: str) -> str:
    """Try to extract the generated LookML block for a field from disk."""
    view_file = run_dir / "lookml" / "views" / f"{view_name}.view.lkml"
    if not view_file.exists():
        return ""
    import re
    content = view_file.read_text()
    pattern = re.compile(
        r"(\s*(?:dimension|measure|dimension_group|filter|parameter):\s+"
        + re.escape(field_name)
        + r"\s*\{)",
        re.MULTILINE,
    )
    match = pattern.search(content)
    if not match:
        return ""
    start = match.start()
    brace_pos = content.index("{", start)
    depth = 0
    end = brace_pos
    for i, ch in enumerate(content[brace_pos:], start=brace_pos):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    return content[start:end].strip()


# ---------------------------------------------------------------------------
# GET /api/migrations/{run_id}/overrides
# ---------------------------------------------------------------------------

@router.get("/migrations/{run_id}/overrides")
def get_overrides(run_id: str, request: Request) -> list[dict[str, Any]]:
    run = _run_dir(request, run_id)
    entries = load_overrides(run)
    return [json.loads(e.model_dump_json()) for e in entries]


# ---------------------------------------------------------------------------
# GET /api/migrations/{run_id}/review-summary
# ---------------------------------------------------------------------------

@router.get("/migrations/{run_id}/review-summary")
def review_summary(run_id: str, request: Request) -> dict[str, Any]:
    run = _run_dir(request, run_id)
    return build_review_summary(run)


# ---------------------------------------------------------------------------
# GET /api/migrations/{run_id}/fields/{field_name}/context
# ---------------------------------------------------------------------------

@router.get("/migrations/{run_id}/fields/{field_name:path}/context")
def field_context(run_id: str, field_name: str, request: Request) -> dict[str, Any]:
    run = _run_dir(request, run_id)
    model = _load_model(run)

    view_name, name = _parse_field_name(field_name)
    view_dict, field_dict = _find_field(model, view_name, name)
    if field_dict is None:
        raise HTTPException(
            status_code=404, detail=f"Field '{field_name}' not found")

    current_lookml = _extract_current_lookml(run, view_name, name)
    return {
        "name": field_dict.get("name"),
        "original_name": field_dict.get("original_name", field_dict.get("name")),
        "view_name": view_name,
        "formula": field_dict.get("formula", ""),
        "sql": field_dict.get("sql", ""),
        "confidence": field_dict.get("confidence"),
        "lookml_type": field_dict.get("lookml_type"),
        "migration_risk": field_dict.get("migration_risk"),
        "reasoning": field_dict.get("reasoning"),
        "needs_human_review": field_dict.get("needs_human_review", False),
        "current_lookml": current_lookml,
    }


# ---------------------------------------------------------------------------
# PUT /api/migrations/{run_id}/fields/{field_name}/accept
# ---------------------------------------------------------------------------

class AcceptFieldRequest(BaseModel):
    lookml: str


@router.put("/migrations/{run_id}/fields/{field_name:path}/accept")
def accept_field(
    run_id: str, field_name: str, body: AcceptFieldRequest, request: Request
) -> dict[str, Any]:
    run = _run_dir(request, run_id)
    view_name, name = _parse_field_name(field_name)
    entry = FieldOverrideEntry(
        field=field_name,
        view=view_name,
        lookml=body.lookml,
    )
    save_override(run, entry)
    return {"field": field_name, "status": "accepted"}


# ---------------------------------------------------------------------------
# POST /api/migrations/{run_id}/apply-overrides
# ---------------------------------------------------------------------------

@router.post("/migrations/{run_id}/apply-overrides")
def apply_overrides_route(run_id: str, request: Request) -> dict[str, Any]:
    run = _run_dir(request, run_id)
    patched = apply_overrides(run)
    return {"patched_files": patched}
