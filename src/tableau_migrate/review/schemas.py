"""Pydantic schemas for the interactive review workflow."""
from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field


class FieldOverrideEntry(BaseModel):
    """A human-accepted LookML override for a single field."""

    field: str
    view: str
    lookml: str
    accepted_at: datetime = Field(
        default_factory=lambda: datetime.now(tz=timezone.utc)
    )

    model_config = {"frozen": False}
