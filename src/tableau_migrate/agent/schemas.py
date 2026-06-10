"""Pydantic schemas for the EnrichedSemanticModel.

These schemas define the contract between the analyze and generate phases:
  analyze phase → EnrichedSemanticModel → generate phase

The model is serialized via .model_dump() into state["semantic_model"].
"""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field


LookMLType = Literal[
    "dimension",
    "measure",
    "dimension_group",
    "derived_table",
    "unsupported",
    "parameter",
]


class FieldSchema(BaseModel):
    """Schema for a single field in the enriched semantic model."""

    name: str
    original_name: str
    lookml_type: LookMLType
    datatype: str
    sql: Optional[str]
    label: str
    description: Optional[str]
    migration_risk: str
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str
    needs_human_review: bool
    formula: Optional[str]
    primary_key: bool
    hidden: bool
    value_format_name: Optional[str]
    timeframes: Optional[List[str]]
    measure_type: Optional[str]
    is_parameter: bool = False
    param_type: Optional[str] = None
    param_default: Optional[str] = None
    param_allowed_values: Optional[List[str]] = None


class HierarchySchema(BaseModel):
    """Schema for a drill-path hierarchy carried through the analyze→generate boundary."""

    name: str
    label: str
    field_names: List[str] = Field(default_factory=list)


class ViewSchema(BaseModel):
    """Schema for a single view (datasource) in the enriched semantic model."""

    model_config = {"extra": "allow"}

    name: str
    source_datasource: str
    sql_table_name: Optional[str] = None
    fields: List[FieldSchema]
    hierarchies: List[HierarchySchema] = Field(default_factory=list)


class RelationshipSchema(BaseModel):
    """Schema for an inferred relationship between two views."""

    left_view: str
    right_view: str
    join_field: str
    relationship: str
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str


class EnrichedSemanticModel(BaseModel):
    """Top-level enriched semantic model produced by the analyze phase."""

    views: List[ViewSchema]
    relationships: List[RelationshipSchema]
    warnings: List[str]


class FieldDescription(BaseModel):
    """Lightweight schema for a single field description from the batch pass."""

    name: str
    description: str


class DescriptionBatch(BaseModel):
    """Structured output schema for a batch of field descriptions."""

    descriptions: List[FieldDescription]
