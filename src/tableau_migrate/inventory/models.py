"""Pydantic models for the workbook inventory."""
from __future__ import annotations

from typing import Dict, List, Optional
from pydantic import BaseModel, Field, computed_field


class JoinInventory(BaseModel):
    """Represents one join relationship extracted from a Tableau datasource."""

    left_table: str
    right_table: str
    join_type: str
    on_clause: str

    model_config = {"frozen": True}


class FieldRef(BaseModel):
    """A lightweight reference to a field used in a worksheet or calculation."""

    name: str
    datatype: Optional[str] = None
    role: Optional[str] = None
    aggregation: Optional[str] = None
    derivation: Optional[str] = None

    model_config = {"frozen": True}


class ParameterInventory(BaseModel):
    """Represents a Tableau parameter extracted from a datasource."""

    name: str
    caption: Optional[str] = None
    datatype: Optional[str] = None
    domain_type: str
    default_value: Optional[str] = None
    range_min: Optional[str] = None
    range_max: Optional[str] = None
    allowed_values: List[str] = Field(default_factory=list)

    model_config = {"frozen": True}


class DrillPathInventory(BaseModel):
    """Represents a single Tableau drill-path hierarchy within a datasource."""

    name: str
    fields: List[str] = Field(default_factory=list)

    model_config = {"frozen": True}


class CalculatedFieldInventory(BaseModel):
    """Represents a calculated field extracted from a data source."""

    name: str
    caption: Optional[str] = None
    datatype: Optional[str] = None
    role: Optional[str] = None
    formula: str = ""
    referenced_fields: List[str] = Field(default_factory=list)
    aggregation: Optional[str] = None
    calculation_class: Optional[str] = None
    bin_size: Optional[float] = None
    bin_size_parameter: Optional[str] = None
    bin_peg: Optional[float] = None

    model_config = {"frozen": True}


class DatasourceInventory(BaseModel):
    """Represents a data source in the workbook."""

    name: str
    caption: Optional[str] = None
    connection_class: Optional[str] = None
    dbname: Optional[str] = None
    server: Optional[str] = None
    db_schema: Optional[str] = None
    table_name: Optional[str] = None
    custom_sql: Optional[str] = None
    fields: List[FieldRef] = Field(default_factory=list)
    calculated_fields: List[CalculatedFieldInventory] = Field(
        default_factory=list)
    parameters: List[ParameterInventory] = Field(default_factory=list)
    drill_paths: List[DrillPathInventory] = Field(default_factory=list)
    joins: List[JoinInventory] = Field(default_factory=list)
    cols_map: Dict[str, str] = Field(default_factory=dict)

    model_config = {"frozen": True}


class WorksheetInventory(BaseModel):
    """Represents a worksheet in the workbook."""

    name: str
    datasource_name: Optional[str] = None
    mark_type: Optional[str] = None
    fields_by_datasource: Dict[str, List[FieldRef]] = Field(
        default_factory=dict
    )
    analytics_features: List[str] = Field(default_factory=list)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def used_fields(self) -> List[FieldRef]:
        """Flat union of all fields across datasources (backward compat)."""
        result: List[FieldRef] = []
        for fields in self.fields_by_datasource.values():
            result.extend(fields)
        return result

    model_config = {"frozen": True}


class DashboardInventory(BaseModel):
    """Represents a dashboard in the workbook."""

    name: str
    worksheets: List[WorksheetInventory] = Field(default_factory=list)

    model_config = {"frozen": True}


class WorkbookInventory(BaseModel):
    """Top-level inventory of a Tableau workbook."""

    workbook_name: Optional[str] = None
    dashboards: List[DashboardInventory] = Field(default_factory=list)
    worksheets: List[WorksheetInventory] = Field(default_factory=list)
    datasources: List[DatasourceInventory] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)

    model_config = {"frozen": True}
