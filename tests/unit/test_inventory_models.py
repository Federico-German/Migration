"""Tests for inventory model changes (tasks 1.1, 3.1, 5.1).

All tests in this file are expected to FAIL (RED) before implementation.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# 1.1 RED: WorksheetInventory.fields_by_datasource and used_fields union
# ---------------------------------------------------------------------------


class TestWorksheetInventoryFieldsByDatasource:
    def test_fields_by_datasource_attribute_exists(self):
        """WorksheetInventory must have a fields_by_datasource dict attribute."""
        from tableau_migrate.inventory.models import WorksheetInventory, FieldRef

        fr_a = FieldRef(name="[Age]", datatype="integer", role="dimension")
        fr_b = FieldRef(name="[Age (bin) Parameter]",
                        datatype="integer", role="dimension")
        ws = WorksheetInventory(
            name="Sheet 1",
            datasource_name="Attrition data",
            fields_by_datasource={
                "Attrition data": [fr_a],
                "Parameters": [fr_b],
            },
        )
        assert ws.fields_by_datasource == {
            "Attrition data": [fr_a],
            "Parameters": [fr_b],
        }

    def test_used_fields_returns_union_of_all_values(self):
        """used_fields must return the flat union of all datasource field lists."""
        from tableau_migrate.inventory.models import WorksheetInventory, FieldRef

        fr_a = FieldRef(name="[Age]", datatype="integer", role="dimension")
        fr_b = FieldRef(name="[Age (bin) Parameter]",
                        datatype="integer", role="dimension")
        ws = WorksheetInventory(
            name="Sheet 1",
            datasource_name="Attrition data",
            fields_by_datasource={
                "Attrition data": [fr_a],
                "Parameters": [fr_b],
            },
        )
        assert set(f.name for f in ws.used_fields) == {
            "[Age]", "[Age (bin) Parameter]"}

    def test_empty_fields_by_datasource_gives_empty_used_fields(self):
        """Empty fields_by_datasource → empty used_fields."""
        from tableau_migrate.inventory.models import WorksheetInventory

        ws = WorksheetInventory(
            name="Empty Sheet",
            datasource_name="ds",
            fields_by_datasource={},
        )
        assert ws.used_fields == []

    def test_backward_compat_used_fields_still_works_without_per_ds(self):
        """WorksheetInventory with no fields_by_datasource defaults gracefully."""
        from tableau_migrate.inventory.models import WorksheetInventory

        ws = WorksheetInventory(name="Sheet", datasource_name="ds")
        assert ws.used_fields == []


# ---------------------------------------------------------------------------
# 3.1 RED: CalculatedFieldInventory with bin attributes
# ---------------------------------------------------------------------------

class TestCalculatedFieldInventoryBinAttrs:
    def test_static_bin_attrs(self):
        """CalculatedFieldInventory must support bin attrs: class, size, peg."""
        from tableau_migrate.inventory.models import CalculatedFieldInventory

        cfi = CalculatedFieldInventory(
            name="[Monthly Income (bin)]",
            formula="[MonthlyIncome]",
            calculation_class="bin",
            bin_size=5297.0,
            bin_peg=0.0,
            bin_size_parameter=None,
        )
        assert cfi.calculation_class == "bin"
        assert cfi.bin_size == 5297.0
        assert cfi.bin_peg == 0.0
        assert cfi.bin_size_parameter is None

    def test_dynamic_bin_attrs(self):
        """CalculatedFieldInventory must support dynamic bin via bin_size_parameter."""
        from tableau_migrate.inventory.models import CalculatedFieldInventory

        cfi = CalculatedFieldInventory(
            name="[Age (bin)]",
            formula="[Age]",
            calculation_class="bin",
            bin_size=None,
            bin_peg=None,
            bin_size_parameter="[Parameters].[Age (bin) Parameter]",
        )
        assert cfi.calculation_class == "bin"
        assert cfi.bin_size is None
        assert cfi.bin_peg is None
        assert cfi.bin_size_parameter == "[Parameters].[Age (bin) Parameter]"

    def test_non_bin_calculation_has_none_attrs(self):
        """Non-bin calculated fields must have None for all bin attrs."""
        from tableau_migrate.inventory.models import CalculatedFieldInventory

        cfi = CalculatedFieldInventory(
            name="[Profit Ratio]",
            formula="SUM([Profit]) / SUM([Sales])",
        )
        assert cfi.calculation_class is None
        assert cfi.bin_size is None
        assert cfi.bin_peg is None
        assert cfi.bin_size_parameter is None


# ---------------------------------------------------------------------------
# 5.1 RED: FieldRef with derivation attribute
# ---------------------------------------------------------------------------

class TestFieldRefDerivation:
    def test_field_ref_has_derivation_attribute(self):
        """FieldRef must accept a derivation attribute."""
        from tableau_migrate.inventory.models import FieldRef

        fr = FieldRef(
            name="[Monthly Income]",
            datatype="real",
            role="measure",
            derivation="Avg",
        )
        assert fr.derivation == "Avg"

    def test_field_ref_derivation_defaults_to_none(self):
        """FieldRef.derivation must default to None."""
        from tableau_migrate.inventory.models import FieldRef

        fr = FieldRef(name="[Age]", datatype="integer", role="dimension")
        assert fr.derivation is None
