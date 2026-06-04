"""Classification result model."""
from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class ClassificationResult(BaseModel):
    """The outcome of classifying a single field."""

    category: str
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str
    provider: Optional[str] = None
    model: Optional[str] = None
    human_review_recommended: bool = False

    model_config = {"frozen": True}
