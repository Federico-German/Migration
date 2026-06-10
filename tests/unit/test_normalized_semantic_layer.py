"""Tests for NormalizedSemanticLayer — source_type field and normalization."""
from __future__ import annotations

import pytest

from tableau_migrate.semantic.models import NormalizedSemanticLayer
from tableau_migrate.semantic.normalize import normalize_inventory
from tableau_migrate.inventory.models import WorkbookInventory


# ---------------------------------------------------------------------------
# NormalizedSemanticLayer model — source_type field
# ---------------------------------------------------------------------------


class TestNormalizedSemanticLayerSourceType:
    def test_default_source_type_is_workbook(self) -> None:
        layer = NormalizedSemanticLayer(
            id="wb_test", name="test", label="Test"
        )
        assert layer.source_type == "workbook"

    def test_accepts_datasource_source_type(self) -> None:
        layer = NormalizedSemanticLayer(
            id="wb_test", name="test", label="Test",
            source_type="datasource",
        )
        assert layer.source_type == "datasource"

    def test_accepts_combined_source_type(self) -> None:
        layer = NormalizedSemanticLayer(
            id="wb_test", name="test", label="Test",
            source_type="combined",
        )
        assert layer.source_type == "combined"

    def test_rejects_invalid_source_type(self) -> None:
        with pytest.raises(Exception):
            NormalizedSemanticLayer(
                id="wb_test", name="test", label="Test",
                source_type="unknown",
            )


# ---------------------------------------------------------------------------
# normalize_inventory with TDS-only input → source_type="datasource"
# ---------------------------------------------------------------------------


class TestNormalizeInventoryTdsOnly:
    def test_tds_only_produces_datasource_source_type(self) -> None:
        wb = WorkbookInventory(
            workbook_name="my_data",
            datasources=[],
            worksheets=[],
            dashboards=[],
        )
        result = normalize_inventory(wb, source_type="datasource")
        assert result.source_type == "datasource"

    def test_default_normalize_produces_workbook_source_type(self) -> None:
        wb = WorkbookInventory(workbook_name="my_wb")
        result = normalize_inventory(wb)
        assert result.source_type == "workbook"

    def test_combined_source_type_propagated(self) -> None:
        wb = WorkbookInventory(workbook_name="my_wb")
        result = normalize_inventory(wb, source_type="combined")
        assert result.source_type == "combined"
