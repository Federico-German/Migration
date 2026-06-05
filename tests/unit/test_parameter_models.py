"""Tests for ParameterInventory, DatasourceInventory.parameters, and NormalizedField parameter metadata."""
import pytest

from tableau_migrate.inventory.models import (
    DatasourceInventory,
    ParameterInventory,
)
from tableau_migrate.semantic.models import NormalizedField


# ---------------------------------------------------------------------------
# 2.1 ParameterInventory model
# ---------------------------------------------------------------------------

class TestParameterInventory:
    def test_construction_range(self):
        p = ParameterInventory(
            name="[Parameter 1]",
            caption="Sales Threshold",
            datatype="integer",
            domain_type="range",
            default_value="500",
            range_min="0",
            range_max="10000",
        )
        assert p.name == "[Parameter 1]"
        assert p.caption == "Sales Threshold"
        assert p.datatype == "integer"
        assert p.domain_type == "range"
        assert p.default_value == "500"
        assert p.range_min == "0"
        assert p.range_max == "10000"
        assert p.allowed_values == []

    def test_construction_list(self):
        p = ParameterInventory(
            name="[Parameter 2]",
            caption="Select Region",
            datatype="string",
            domain_type="list",
            default_value="East",
            allowed_values=["East", "West", "South", "North"],
        )
        assert p.domain_type == "list"
        assert p.allowed_values == ["East", "West", "South", "North"]
        assert p.range_min is None
        assert p.range_max is None

    def test_construction_all_domain(self):
        p = ParameterInventory(
            name="[Parameter 4]",
            caption="Free Text",
            datatype="string",
            domain_type="all",
            default_value="default",
        )
        assert p.domain_type == "all"
        assert p.allowed_values == []
        assert p.range_min is None
        assert p.range_max is None

    def test_frozen_immutability(self):
        p = ParameterInventory(
            name="[P1]",
            datatype="integer",
            domain_type="range",
            default_value="0",
        )
        with pytest.raises(Exception):
            p.name = "changed"  # type: ignore

    def test_optional_fields_default_none(self):
        p = ParameterInventory(
            name="[P]",
            datatype="string",
            domain_type="all",
            default_value="x",
        )
        assert p.caption is None
        assert p.range_min is None
        assert p.range_max is None
        assert p.allowed_values == []

    def test_field_access(self):
        p = ParameterInventory(
            name="[P]",
            caption="My Param",
            datatype="date",
            domain_type="range",
            default_value="2020-01-01",
        )
        assert p.caption == "My Param"
        assert p.datatype == "date"


# ---------------------------------------------------------------------------
# 2.3 DatasourceInventory.parameters field
# ---------------------------------------------------------------------------

class TestDatasourceInventoryParameters:
    def test_parameters_defaults_to_empty(self):
        ds = DatasourceInventory(name="ds1")
        assert ds.parameters == []

    def test_parameters_accepts_items(self):
        p = ParameterInventory(
            name="[P1]",
            datatype="integer",
            domain_type="range",
            default_value="5",
        )
        ds = DatasourceInventory(name="ds1", parameters=[p])
        assert len(ds.parameters) == 1
        assert ds.parameters[0].name == "[P1]"

    def test_parameters_round_trip_model_dump(self):
        p = ParameterInventory(
            name="[P1]",
            caption="Threshold",
            datatype="integer",
            domain_type="range",
            default_value="500",
            range_min="0",
            range_max="1000",
        )
        ds = DatasourceInventory(name="myds", parameters=[p])
        dumped = ds.model_dump()
        restored = DatasourceInventory.model_validate(dumped)
        assert len(restored.parameters) == 1
        assert restored.parameters[0].name == "[P1]"
        assert restored.parameters[0].range_min == "0"
        assert restored.parameters[0].range_max == "1000"

    def test_parameters_round_trip_list(self):
        params = [
            ParameterInventory(
                name="[P1]", datatype="integer", domain_type="range", default_value="1"),
            ParameterInventory(name="[P2]", datatype="string", domain_type="list",
                               default_value="A", allowed_values=["A", "B"]),
        ]
        ds = DatasourceInventory(name="ds", parameters=params)
        dumped = ds.model_dump()
        restored = DatasourceInventory.model_validate(dumped)
        assert len(restored.parameters) == 2
        assert restored.parameters[1].allowed_values == ["A", "B"]


# ---------------------------------------------------------------------------
# 2.5 NormalizedField parameter metadata
# ---------------------------------------------------------------------------

class TestNormalizedFieldParameterMetadata:
    def test_is_parameter_false_by_default(self):
        f = NormalizedField(id="f1", name="sales", label="Sales")
        assert f.is_parameter is False

    def test_param_fields_none_by_default(self):
        f = NormalizedField(id="f1", name="sales", label="Sales")
        assert f.param_domain_type is None
        assert f.param_default_value is None
        assert f.param_allowed_values is None
        assert f.param_range is None

    def test_parameter_field_carries_metadata(self):
        f = NormalizedField(
            id="p1",
            name="sales_threshold",
            label="Sales Threshold",
            is_parameter=True,
            param_domain_type="range",
            param_default_value="500",
            param_range={"min": "0", "max": "10000"},
        )
        assert f.is_parameter is True
        assert f.param_domain_type == "range"
        assert f.param_default_value == "500"
        assert f.param_range == {"min": "0", "max": "10000"}
        assert f.param_allowed_values is None

    def test_list_parameter_field(self):
        f = NormalizedField(
            id="p2",
            name="select_region",
            label="Select Region",
            is_parameter=True,
            param_domain_type="list",
            param_default_value="East",
            param_allowed_values=["East", "West", "South", "North"],
        )
        assert f.is_parameter is True
        assert f.param_allowed_values == ["East", "West", "South", "North"]
        assert f.param_range is None

    def test_frozen_with_param_fields(self):
        f = NormalizedField(
            id="p1",
            name="threshold",
            label="Threshold",
            is_parameter=True,
            param_domain_type="range",
        )
        with pytest.raises(Exception):
            f.is_parameter = False  # type: ignore
