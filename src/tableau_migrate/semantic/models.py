"""Pydantic models for the normalized semantic representation."""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class NormalizedJoinRelationship(BaseModel):
    """A deterministic join relationship extracted from Tableau XML."""

    left_view: str
    right_view: str
    join_type: str
    relationship: str
    sql_on: str

    model_config = {"frozen": True}


class NormalizedField(BaseModel):
    """A normalized field (dimension, measure, or calculated field)."""

    id: str
    name: str
    label: str
    datatype: Optional[str] = None
    role: Optional[str] = None
    formula: Optional[str] = None
    referenced_fields: List[str] = Field(default_factory=list)
    aggregation: Optional[str] = None
    is_parameter: bool = False
    param_domain_type: Optional[str] = None
    param_default_value: Optional[str] = None
    param_allowed_values: Optional[List[str]] = None
    param_range: Optional[Dict[str, Any]] = None
    original_tableau_name: Optional[str] = None
    calculation_class: Optional[str] = None
    bin_size: Optional[float] = None
    bin_size_parameter: Optional[str] = None
    bin_peg: Optional[float] = None

    model_config = {"frozen": True}


class NormalizedHierarchy(BaseModel):
    """A normalized drill-path hierarchy from a Tableau datasource."""

    name: str
    label: str
    field_names: List[str] = Field(default_factory=list)

    model_config = {"frozen": True}


class NormalizedDatasource(BaseModel):
    """A normalized data source."""

    id: str
    name: str
    label: str
    connection_class: Optional[str] = None
    dbname: Optional[str] = None
    server: Optional[str] = None
    db_schema: Optional[str] = None
    table_name: Optional[str] = None
    custom_sql: Optional[str] = None
    source_table: Optional[str] = None
    fields: List[NormalizedField] = Field(default_factory=list)
    hierarchies: List[NormalizedHierarchy] = Field(default_factory=list)

    model_config = {"frozen": True}


class NormalizedWorksheet(BaseModel):
    """A normalized worksheet."""

    id: str
    name: str
    label: str
    datasource_name: Optional[str] = None
    mark_type: Optional[str] = None
    used_field_names: List[str] = Field(default_factory=list)

    model_config = {"frozen": True}


class NormalizedDashboard(BaseModel):
    """A normalized dashboard."""

    id: str
    name: str
    label: str
    worksheet_names: List[str] = Field(default_factory=list)

    model_config = {"frozen": True}


class NormalizedSemanticLayer(BaseModel):
    """Top-level normalized semantic layer model."""

    id: str
    name: str
    label: str
    source_type: Literal["workbook", "datasource", "combined"] = "workbook"
    dashboards: List[NormalizedDashboard] = Field(default_factory=list)
    worksheets: List[NormalizedWorksheet] = Field(default_factory=list)
    datasources: List[NormalizedDatasource] = Field(default_factory=list)
    join_relationships: List[NormalizedJoinRelationship] = Field(
        default_factory=list
    )
    warnings: List[str] = Field(default_factory=list)

    model_config = {"frozen": True}


NormalizedWorkbook = NormalizedSemanticLayer
