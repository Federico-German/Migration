"""Translation result model for calculated field translations."""
from __future__ import annotations

from typing import Optional
from pydantic import BaseModel


class TranslationResult(BaseModel):
    """The outcome of translating a Tableau formula."""

    status: str
    sql_candidate: Optional[str] = None
    is_high_risk: bool = False
    reason: str = ""
    warning: Optional[str] = None
    llm_suggestion: Optional[str] = None

    model_config = {"frozen": True}
