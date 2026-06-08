"""Routes: GET /api/migrations/{id}/graph|model|lookml|reports|reasoning."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request

router = APIRouter()


def _normalize_reasoning_record(entry: dict) -> dict:
    """Normalize a reasoning log entry for the UI's ReasoningRecord shape."""
    chain = entry.get("reasoning_chain", [])
    if isinstance(chain, list):
        chain = "\n".join(chain)
    return {
        **entry,
        "reasoning_chain": chain,
        "field": entry.get("decision") or entry.get("phase"),
        "view": entry.get("phase"),
    }


def _run_dir(request: Request, run_id: str) -> Path:
    p = Path(request.app.state.output_root) / run_id
    if not p.exists():
        raise HTTPException(
            status_code=404, detail=f"Run '{run_id}' not found"
        )
    return p


@router.get("/migrations/{run_id}/graph")
def get_graph(run_id: str, request: Request) -> Any:
    run = _run_dir(request, run_id)
    graph_file = run / "semantic_graph.json"
    if not graph_file.exists():
        raise HTTPException(status_code=404, detail="Graph not found")
    return json.loads(graph_file.read_text())


@router.get("/migrations/{run_id}/model")
def get_model(run_id: str, request: Request) -> Any:
    run = _run_dir(request, run_id)
    model_file = run / "normalized_semantic_model.json"
    if not model_file.exists():
        raise HTTPException(status_code=404, detail="Model not found")
    return json.loads(model_file.read_text())


@router.get("/migrations/{run_id}/lookml")
def get_lookml(run_id: str, request: Request) -> dict[str, str]:
    run = _run_dir(request, run_id)
    result: dict[str, str] = {}
    # Scan lookml/ subdirectory if it exists
    lookml_root = run / "lookml"
    if lookml_root.exists():
        for f in lookml_root.rglob("*.lkml"):
            result[str(f.relative_to(run))] = f.read_text()
    # Also scan run root directly (generate phase writes here)
    for f in run.glob("*.lkml"):
        result[f.name] = f.read_text()
    if not result:
        raise HTTPException(status_code=404, detail="LookML not found")
    return result


@router.get("/migrations/{run_id}/reports")
def get_reports(run_id: str, request: Request) -> dict[str, str]:
    run = _run_dir(request, run_id)
    reports_dir = run / "reports"
    if not reports_dir.exists():
        raise HTTPException(status_code=404, detail="Reports not found")
    result: dict[str, str] = {}
    for f in reports_dir.iterdir():
        if f.is_file():
            result[f.name] = f.read_text()
    return result


@router.get("/migrations/{run_id}/reasoning")
def get_reasoning(run_id: str, request: Request) -> Any:
    run = _run_dir(request, run_id)
    reasoning_file = run / "reasoning_log.json"
    if reasoning_file.exists():
        raw = json.loads(reasoning_file.read_text())
        if isinstance(raw, list):
            return [_normalize_reasoning_record(r) for r in raw]
        return raw
    # Fall back: extract reasoning records from events.jsonl
    events_file = run / "events.jsonl"
    if not events_file.exists():
        raise HTTPException(status_code=404, detail="Reasoning log not found")
    records: list[Any] = []
    with events_file.open() as fh:
        for line in fh:
            try:
                evt = json.loads(line)
            except json.JSONDecodeError:
                continue
            if evt.get("type") == "node":
                data = evt.get("data") or {}
                for entry in data.get("reasoning_log", []):
                    records.append(_normalize_reasoning_record(entry))
    if not records:
        raise HTTPException(status_code=404, detail="Reasoning log not found")
    return records
