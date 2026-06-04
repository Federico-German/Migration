"""LLM audit record model."""
from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class LLMAuditRecord(BaseModel):
    """A single audit record for one LLM call."""

    provider: str
    model: str
    input_summary: str
    output_summary: str
    decision: str
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str
    human_review_recommended: bool = False
    warning: Optional[str] = None

    model_config = {"frozen": True}
