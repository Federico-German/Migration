"""Build a review summary from a completed migration run."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def build_review_summary(run_dir: Path) -> dict[str, Any]:
    """Return a summary of fields that need human review.

    Reads ``normalized_semantic_model.json`` from *run_dir* and counts
    total fields, auto-translated fields, and fields flagged as
    ``needs_human_review``.

    Returns a dict with keys:
        total_fields, auto_translated, needs_review, review_fields
    """
    model_file = run_dir / "normalized_semantic_model.json"
    if not model_file.exists():
        return {
            "total_fields": 0,
            "auto_translated": 0,
            "needs_review": 0,
            "review_fields": [],
        }

    model: dict[str, Any] = json.loads(model_file.read_text())
    review_fields: list[dict[str, Any]] = []
    total = 0

    for view in model.get("views", []):
        view_name = view.get("name", "")
        for field in view.get("fields", []):
            total += 1
            if field.get("needs_human_review"):
                review_fields.append({
                    "field": f"{view_name}.{field.get('name', '')}",
                    "confidence": field.get("confidence"),
                    "lookml_type": field.get("lookml_type"),
                    "formula": field.get("formula", ""),
                    "migration_risk": field.get("migration_risk"),
                    "reasoning": field.get("reasoning"),
                })

    return {
        "total_fields": total,
        "auto_translated": total - len(review_fields),
        "needs_review": len(review_fields),
        "review_fields": review_fields,
    }
