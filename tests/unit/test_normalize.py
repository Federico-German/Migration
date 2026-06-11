"""Tests for NormalizedField bin metadata propagation (tasks 3.5, 3.6).

RED phase: must fail before implementation.
"""
from __future__ import annotations


# ---------------------------------------------------------------------------
# 3.5 RED: NormalizedField carries bin metadata
# ---------------------------------------------------------------------------

class TestNormalizedFieldBinMetadata:
    def test_normalized_field_has_bin_attrs(self):
        """NormalizedField must accept bin metadata fields."""
        from tableau_migrate.semantic.models import NormalizedField

        nf = NormalizedField(
            id="field_abc",
            name="monthly_income_bin",
            label="Monthly Income (bin)",
            calculation_class="bin",
            bin_size=5297.0,
            bin_peg=0.0,
            bin_size_parameter=None,
        )
        assert nf.calculation_class == "bin"
        assert nf.bin_size == 5297.0
        assert nf.bin_peg == 0.0
        assert nf.bin_size_parameter is None

    def test_normalized_field_bin_attrs_default_to_none(self):
        """NormalizedField without bin attrs must default to None."""
        from tableau_migrate.semantic.models import NormalizedField

        nf = NormalizedField(
            id="field_abc",
            name="age",
            label="Age",
        )
        assert nf.calculation_class is None
        assert nf.bin_size is None
        assert nf.bin_peg is None
        assert nf.bin_size_parameter is None


# ---------------------------------------------------------------------------
# 3.6 RED: _normalize_datasources propagates bin metadata from CalculatedFieldInventory
# ---------------------------------------------------------------------------

class TestNormalizeBinMetadataPropagation:
    def _make_inventory_with_bin(self):
        from tableau_migrate.inventory.models import (
            CalculatedFieldInventory,
            DatasourceInventory,
            WorkbookInventory,
        )
        return WorkbookInventory(
            workbook_name="HR",
            datasources=[
                DatasourceInventory(
                    name="hr_data",
                    caption="HR Data",
                    calculated_fields=[
                        CalculatedFieldInventory(
                            name="[Monthly Income (bin)]",
                            formula="[MonthlyIncome]",
                            calculation_class="bin",
                            bin_size=5297.0,
                            bin_peg=0.0,
                        ),
                        CalculatedFieldInventory(
                            name="[Age (bin)]",
                            formula="[Age]",
                            calculation_class="bin",
                            bin_size_parameter=(
                                "[Parameters].[Age (bin) Parameter]"
                            ),
                        ),
                    ],
                ),
            ],
        )

    def test_static_bin_propagates_to_normalized_field(self):
        """Static bin NormalizedField must carry bin_size and bin_peg."""
        from tableau_migrate.semantic.normalize import normalize_inventory

        inv = self._make_inventory_with_bin()
        normalized = normalize_inventory(inv)

        ds = normalized.datasources[0]
        bin_field = next(
            f for f in ds.fields
            if "monthly_income" in f.name
        )
        assert bin_field.calculation_class == "bin"
        assert bin_field.bin_size == 5297.0
        assert bin_field.bin_peg == 0.0
        assert bin_field.bin_size_parameter is None

    def test_dynamic_bin_propagates_to_normalized_field(self):
        """Dynamic bin NormalizedField must carry bin_size_parameter."""
        from tableau_migrate.semantic.normalize import normalize_inventory

        inv = self._make_inventory_with_bin()
        normalized = normalize_inventory(inv)

        ds = normalized.datasources[0]
        bin_field = next(
            f for f in ds.fields
            if "age_bin" in f.name
        )
        assert bin_field.calculation_class == "bin"
        assert bin_field.bin_size_parameter is not None

    # ---------------------------------------------------------------------------
    # 2.1 RED: NormalizedWorksheet has mark_type field
    # ---------------------------------------------------------------------------

    def test_normalized_worksheet_has_mark_type_field(self):
        """NormalizedWorksheet must have mark_type attribute defaulting to None."""
        from tableau_migrate.semantic.models import NormalizedWorksheet

        ws = NormalizedWorksheet(
            id="test-id",
            name="sheet",
            label="Sheet",
        )
        assert hasattr(ws, "mark_type")
        assert ws.mark_type is None

    def test_normalized_worksheet_mark_type_can_be_set(self):
        """NormalizedWorksheet must accept a string mark_type value."""
        from tableau_migrate.semantic.models import NormalizedWorksheet

        ws = NormalizedWorksheet(
            id="test-id",
            name="sheet",
            label="Sheet",
            mark_type="Bar",
        )
        assert ws.mark_type == "Bar"

    # ---------------------------------------------------------------------------
    # 2.3 RED: normalize_inventory passes mark_type through to NormalizedWorksheet
    # ---------------------------------------------------------------------------

    def test_mark_type_passed_through_normalization(self):
        """mark_type from WorksheetInventory must appear on NormalizedWorksheet."""
        from tableau_migrate.inventory.models import (
            DatasourceInventory,
            WorkbookInventory,
            WorksheetInventory,
        )
        from tableau_migrate.semantic.normalize import normalize_inventory

        inv = WorkbookInventory(
            workbook_name="Test",
            datasources=[
                DatasourceInventory(name="ds1", caption="DS1"),
            ],
            worksheets=[
                WorksheetInventory(
                    name="Bar Sheet",
                    mark_type="Bar",
                    datasource_name="ds1",
                ),
                WorksheetInventory(
                    name="Pie Sheet",
                    mark_type="Pie",
                    datasource_name="ds1",
                ),
                WorksheetInventory(
                    name="No Mark Sheet",
                    mark_type=None,
                    datasource_name="ds1",
                ),
            ],
        )
        normalized = normalize_inventory(inv)
        ws_map = {ws.label: ws.mark_type for ws in normalized.worksheets}

        assert ws_map["Bar Sheet"] == "Bar"
        assert ws_map["Pie Sheet"] == "Pie"
        assert ws_map["No Mark Sheet"] is None

    def test_non_bin_field_has_no_bin_metadata(self):
        """Non-bin fields must not receive bin metadata during normalization."""
        from tableau_migrate.inventory.models import (
            CalculatedFieldInventory,
            DatasourceInventory,
            WorkbookInventory,
        )
        from tableau_migrate.semantic.normalize import normalize_inventory

        inv = WorkbookInventory(
            workbook_name="Sales",
            datasources=[
                DatasourceInventory(
                    name="sales",
                    caption="Sales",
                    calculated_fields=[
                        CalculatedFieldInventory(
                            name="[Profit Ratio]",
                            formula="SUM([Profit]) / SUM([Sales])",
                        ),
                    ],
                ),
            ],
        )
        normalized = normalize_inventory(inv)
        ds = normalized.datasources[0]
        field = ds.fields[0]
        assert field.calculation_class is None
        assert field.bin_size is None
