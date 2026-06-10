"""Unit tests for inventory/merge.py — caption-based TDS+workbook merge."""
from __future__ import annotations

from tableau_migrate.inventory.merge import merge_tds_into_workbook
from tableau_migrate.inventory.models import (
    DatasourceInventory,
    FieldRef,
    WorkbookInventory,
    WorksheetInventory,
    DashboardInventory,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _ds(
    name: str,
    caption: str | None = None,
    fields: list[FieldRef] | None = None,
) -> DatasourceInventory:
    return DatasourceInventory(
        name=name,
        caption=caption,
        fields=fields or [],
    )


def _field(name: str) -> FieldRef:
    return FieldRef(name=name, datatype="string", role="dimension")


def _wb(
    datasources: list[DatasourceInventory],
    worksheets: list[WorksheetInventory] | None = None,
    dashboards: list[DashboardInventory] | None = None,
    warnings: list[str] | None = None,
) -> WorkbookInventory:
    return WorkbookInventory(
        workbook_name="Test Workbook",
        datasources=datasources,
        worksheets=worksheets or [],
        dashboards=dashboards or [],
        warnings=warnings or [],
    )


# ---------------------------------------------------------------------------
# Caption matching — core behavior
# ---------------------------------------------------------------------------


class TestMergeMatchingCaption:
    def test_matching_caption_replaces_stub(self) -> None:
        tds_fields = [_field("[Revenue]"), _field("[Category]")]
        wb = _wb([_ds("federated.abc", caption="Sales Data", fields=[])])
        tds = [_ds("Sales Data", caption="Sales Data", fields=tds_fields)]
        result = merge_tds_into_workbook(wb, tds)
        ds = result.datasources[0]
        field_names = [f.name for f in ds.fields]
        assert "[Revenue]" in field_names
        assert "[Category]" in field_names

    def test_workbook_internal_name_preserved(self) -> None:
        wb = _wb([_ds("federated.abc123", caption="Sales Data")])
        tds = [_ds("Sales Data", caption="Sales Data",
                   fields=[_field("[Rev]")])]
        result = merge_tds_into_workbook(wb, tds)
        assert result.datasources[0].name == "federated.abc123"

    def test_caption_from_tds_replaces_thin_stub(self) -> None:
        stub_fields = [_field("[X]")]
        tds_fields = [_field("[A]"), _field("[B]"), _field("[C]")]
        wb = _wb([_ds("fed.1", caption="Orders", fields=stub_fields)])
        tds = [_ds("Orders", caption="Orders", fields=tds_fields)]
        result = merge_tds_into_workbook(wb, tds)
        assert len(result.datasources[0].fields) == 3

    def test_no_warnings_when_all_match(self) -> None:
        wb = _wb([_ds("fed.1", caption="Sales")])
        tds = [_ds("Sales", caption="Sales", fields=[_field("[Rev]")])]
        result = merge_tds_into_workbook(wb, tds)
        assert result.warnings == []


# ---------------------------------------------------------------------------
# Unmatched datasources — warning behavior
# ---------------------------------------------------------------------------


class TestMergeUnmatched:
    def test_unmatched_workbook_ds_kept_as_is(self) -> None:
        original_fields = [_field("[Old]")]
        wb = _wb([_ds("fed.1", caption="Orders", fields=original_fields)])
        tds = [_ds("Sales Data", caption="Sales Data",
                   fields=[_field("[New]")])]
        result = merge_tds_into_workbook(wb, tds)
        assert result.datasources[0].caption == "Orders"
        assert result.datasources[0].fields[0].name == "[Old]"

    def test_unmatched_workbook_ds_emits_warning(self) -> None:
        wb = _wb([_ds("fed.1", caption="Orders")])
        tds = [_ds("Sales", caption="Sales", fields=[_field("[Rev]")])]
        result = merge_tds_into_workbook(wb, tds)
        warning_text = " ".join(result.warnings).lower()
        assert "orders" in warning_text or "match" in warning_text

    def test_unmatched_tds_ds_emits_warning(self) -> None:
        wb = _wb([_ds("fed.1", caption="Sales")])
        tds = [
            _ds("Sales", caption="Sales", fields=[_field("[Rev]")]),
            _ds("Inventory", caption="Inventory", fields=[_field("[Stock]")]),
        ]
        result = merge_tds_into_workbook(wb, tds)
        warning_text = " ".join(result.warnings).lower()
        assert "inventory" in warning_text or "match" in warning_text

    def test_ds_with_no_caption_not_matched(self) -> None:
        original_fields = [_field("[Old]")]
        wb = _wb([_ds("fed.1", caption=None, fields=original_fields)])
        tds = [_ds("Sales", caption="Sales", fields=[_field("[New]")])]
        result = merge_tds_into_workbook(wb, tds)
        assert result.datasources[0].fields[0].name == "[Old]"

    def test_ds_with_no_caption_emits_warning(self) -> None:
        wb = _wb([_ds("fed.1", caption=None)])
        tds = [_ds("Sales", caption="Sales", fields=[_field("[New]")])]
        result = merge_tds_into_workbook(wb, tds)
        assert len(result.warnings) >= 1


# ---------------------------------------------------------------------------
# Worksheets and dashboards preservation
# ---------------------------------------------------------------------------


class TestMergePreservesWorkbookStructure:
    def test_worksheets_preserved(self) -> None:
        ws = WorksheetInventory(name="Sheet 1", datasource_name="fed.1")
        wb = _wb(
            datasources=[_ds("fed.1", caption="Sales")],
            worksheets=[ws],
        )
        tds = [_ds("Sales", caption="Sales", fields=[_field("[Rev]")])]
        result = merge_tds_into_workbook(wb, tds)
        assert len(result.worksheets) == 1
        assert result.worksheets[0].name == "Sheet 1"

    def test_dashboards_preserved(self) -> None:
        db = DashboardInventory(name="Overview")
        wb = _wb(
            datasources=[_ds("fed.1", caption="Sales")],
            dashboards=[db],
        )
        tds = [_ds("Sales", caption="Sales", fields=[_field("[Rev]")])]
        result = merge_tds_into_workbook(wb, tds)
        assert len(result.dashboards) == 1
        assert result.dashboards[0].name == "Overview"

    def test_workbook_name_preserved(self) -> None:
        wb = _wb([_ds("fed.1", caption="Sales")])
        tds = [_ds("Sales", caption="Sales", fields=[_field("[Rev]")])]
        result = merge_tds_into_workbook(wb, tds)
        assert result.workbook_name == "Test Workbook"


# ---------------------------------------------------------------------------
# Determinism
# ---------------------------------------------------------------------------


class TestMergeDeterminism:
    def test_same_input_same_output(self) -> None:
        wb = _wb([_ds("fed.1", caption="Sales", fields=[_field("[Old]")])])
        tds = [_ds("Sales", caption="Sales", fields=[_field("[New]")])]
        result1 = merge_tds_into_workbook(wb, tds)
        result2 = merge_tds_into_workbook(wb, tds)
        assert result1 == result2
