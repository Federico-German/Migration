"""Fixture-based normalization tests — multi-table splitting (3.11/3.12)."""
from __future__ import annotations

from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures"


@pytest.fixture
def salesforce_normalized():
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory

    twbx = FIXTURES_DIR / "salesforce_open_pipeline.twbx"
    doc = load_workbook(twbx)
    inventory = extract_inventory(doc)
    return normalize_inventory(inventory)


class TestSalesforceNormalizationSplit:
    """3.11 RED: salesforce normalization produces 7+ NormalizedDatasource objects."""

    def test_primary_datasource_split_into_multiple(self, salesforce_normalized):
        assert len(salesforce_normalized.datasources) >= 7, (
            f"Expected ≥7 datasources, got "
            f"{len(salesforce_normalized.datasources)}: "
            f"{[d.name for d in salesforce_normalized.datasources]}"
        )

    def test_datasources_include_expected_views(self, salesforce_normalized):
        view_names = {d.name for d in salesforce_normalized.datasources}
        expected = {
            "opportunities", "owned_by", "account",
            "manager", "opportunitylineitem",
            "opportunityhistory", "opportunitystage",
        }
        missing = expected - view_names
        assert not missing, (
            f"Missing views: {missing}. Got: {view_names}"
        )

    def test_join_relationships_are_non_empty(self, salesforce_normalized):
        assert len(salesforce_normalized.join_relationships) >= 6, (
            f"Expected ≥6 join_relationships, "
            f"got {len(salesforce_normalized.join_relationships)}"
        )

    def test_join_relationships_have_sql_on(self, salesforce_normalized):
        for rel in salesforce_normalized.join_relationships:
            assert rel.sql_on, (
                f"Relationship {rel.left_view!r}->{rel.right_view!r} "
                f"has empty sql_on"
            )

    def test_all_split_datasources_have_source_table(self, salesforce_normalized):
        for ds in salesforce_normalized.datasources:
            if ds.source_table is not None:
                assert ds.source_table != "", (
                    f"Datasource {ds.name!r} has empty source_table"
                )
