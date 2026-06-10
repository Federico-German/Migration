"""Caption-based merge of TDS datasources into a WorkbookInventory."""
from __future__ import annotations

from typing import List

from tableau_migrate.inventory.models import (
    DatasourceInventory,
    WorkbookInventory,
)


def merge_tds_into_workbook(
    wb: WorkbookInventory,
    tds_datasources: List[DatasourceInventory],
) -> WorkbookInventory:
    """Merge TDS datasource definitions into a workbook inventory by caption.

    For each workbook datasource stub, looks for a TDS datasource with the
    same ``caption``.  On match, the TDS datasource replaces the stub while
    the workbook's internal ``name`` (used by worksheet references) is
    preserved.

    Unmatched workbook datasources are kept unchanged with a warning.
    TDS datasources that have no matching workbook stub also produce a warning.

    Args:
        wb: The workbook inventory (may contain thin datasource stubs).
        tds_datasources: Datasource inventories loaded from TDS files.

    Returns:
        A new WorkbookInventory with enriched datasources and any merge
        warnings appended.
    """
    warnings: List[str] = list(wb.warnings)

    tds_by_caption = {
        ds.caption: ds
        for ds in tds_datasources
        if ds.caption is not None
    }
    matched_captions: set[str] = set()

    merged: List[DatasourceInventory] = []
    for wb_ds in wb.datasources:
        if wb_ds.caption is None:
            warnings.append(
                f"Workbook datasource {wb_ds.name!r} has no caption and "
                "cannot be matched to a TDS file."
            )
            merged.append(wb_ds)
            continue

        if wb_ds.caption in tds_by_caption:
            tds_ds = tds_by_caption[wb_ds.caption]
            matched_captions.add(wb_ds.caption)
            enriched = tds_ds.model_copy(update={"name": wb_ds.name})
            merged.append(enriched)
        else:
            warnings.append(
                f"Workbook datasource {wb_ds.caption!r} has no matching "
                "TDS data source file."
            )
            merged.append(wb_ds)

    for tds_ds in tds_datasources:
        if tds_ds.caption and tds_ds.caption not in matched_captions:
            warnings.append(
                f"TDS data source {tds_ds.caption!r} has no matching "
                "workbook datasource."
            )

    return wb.model_copy(update={
        "datasources": merged,
        "warnings": warnings,
    })
