"""Tests for parameter normalization in semantic/normalize.py (task 4.1)."""
from tableau_migrate.inventory.models import (
    DatasourceInventory,
    FieldRef,
    ParameterInventory,
    WorkbookInventory,
)
from tableau_migrate.semantic.normalize import normalize_inventory


def _make_workbook_with_params(**kwargs) -> WorkbookInventory:
    params = kwargs.get("parameters", [])
    fields = kwargs.get("fields", [])
    ds = DatasourceInventory(
        name="Parameters",
        caption="Parameters",
        parameters=params,
        fields=fields,
    )
    return WorkbookInventory(datasources=[ds])


class TestParameterNormalization:
    def test_parameter_produces_normalized_field_with_is_parameter_true(self):
        p = ParameterInventory(
            name="[Parameter 1]",
            caption="Sales Threshold",
            datatype="integer",
            domain_type="range",
            default_value="500",
        )
        wb = _make_workbook_with_params(parameters=[p])
        norm = normalize_inventory(wb)
        ds = norm.datasources[0]
        assert len(ds.fields) == 1
        f = ds.fields[0]
        assert f.is_parameter is True
        assert f.param_domain_type == "range"
        assert f.param_default_value == "500"

    def test_parameter_name_uses_caption(self):
        p = ParameterInventory(
            name="[Parameter 1]",
            caption="Sales Threshold",
            datatype="integer",
            domain_type="range",
            default_value="500",
        )
        wb = _make_workbook_with_params(parameters=[p])
        norm = normalize_inventory(wb)
        f = norm.datasources[0].fields[0]
        assert f.name == "sales_threshold"
        assert f.label == "Sales Threshold"

    def test_parameter_name_falls_back_to_bracket_stripped_name(self):
        p = ParameterInventory(
            name="[Parameter 1]",
            datatype="integer",
            domain_type="range",
            default_value="0",
        )
        wb = _make_workbook_with_params(parameters=[p])
        norm = normalize_inventory(wb)
        f = norm.datasources[0].fields[0]
        assert f.name == "parameter_1"

    def test_list_parameter_carries_metadata(self):
        p = ParameterInventory(
            name="[Parameter 2]",
            caption="Select Region",
            datatype="string",
            domain_type="list",
            default_value="East",
            allowed_values=["East", "West", "South", "North"],
        )
        wb = _make_workbook_with_params(parameters=[p])
        norm = normalize_inventory(wb)
        f = norm.datasources[0].fields[0]
        assert f.is_parameter is True
        assert f.param_domain_type == "list"
        assert f.param_allowed_values == ["East", "West", "South", "North"]
        assert f.param_default_value == "East"

    def test_range_parameter_carries_range_metadata(self):
        p = ParameterInventory(
            name="[P1]",
            caption="Threshold",
            datatype="integer",
            domain_type="range",
            default_value="500",
            range_min="0",
            range_max="10000",
        )
        wb = _make_workbook_with_params(parameters=[p])
        norm = normalize_inventory(wb)
        f = norm.datasources[0].fields[0]
        assert f.param_range == {"min": "0", "max": "10000"}

    def test_non_parameter_fields_have_is_parameter_false(self):
        f_ref = FieldRef(name="[Sales]", datatype="real", role="measure")
        ds = DatasourceInventory(name="salesdata", fields=[f_ref])
        wb = WorkbookInventory(datasources=[ds])
        norm = normalize_inventory(wb)
        f = norm.datasources[0].fields[0]
        assert f.is_parameter is False
        assert f.param_domain_type is None
        assert f.param_allowed_values is None
        assert f.param_range is None

    def test_parameter_names_participate_in_collision_resolution(self):
        p1 = ParameterInventory(
            name="[Parameter 1]",
            caption="Threshold",
            datatype="integer",
            domain_type="range",
            default_value="1",
        )
        p2 = ParameterInventory(
            name="[Parameter 2]",
            caption="Threshold",
            datatype="integer",
            domain_type="range",
            default_value="2",
        )
        wb = _make_workbook_with_params(parameters=[p1, p2])
        norm = normalize_inventory(wb)
        names = [f.name for f in norm.datasources[0].fields]
        assert len(set(names)) == 2
        assert "threshold" in names
        assert "threshold_2" in names

    def test_parameters_and_fields_mixed_collision_pool(self):
        f_ref = FieldRef(name="[Threshold]", datatype="real", role="measure")
        p = ParameterInventory(
            name="[Parameter 1]",
            caption="Threshold",
            datatype="integer",
            domain_type="range",
            default_value="0",
        )
        ds = DatasourceInventory(
            name="ds",
            fields=[f_ref],
            parameters=[p],
        )
        wb = WorkbookInventory(datasources=[ds])
        norm = normalize_inventory(wb)
        names = [f.name for f in norm.datasources[0].fields]
        assert len(set(names)) == 2
