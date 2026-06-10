"""Fixture-based tests for join extraction (2.7 RED)."""
from __future__ import annotations

from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures"


@pytest.fixture
def salesforce_inventory():
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory

    twbx = FIXTURES_DIR / "salesforce_open_pipeline.twbx"
    doc = load_workbook(twbx)
    return extract_inventory(doc)


class TestSalesforceJoinExtraction:
    """2.7 RED: salesforce_open_pipeline.twbx produces ≥7 JoinInventory entries."""

    def test_primary_datasource_has_at_least_6_joins(self, salesforce_inventory):
        primary = next(
            ds for ds in salesforce_inventory.datasources
            if ds.joins
        )
        assert len(primary.joins) >= 6, (
            f"Expected ≥6 joins, got {len(primary.joins)}: "
            f"{[j.right_table for j in primary.joins]}"
        )

    def test_joins_cover_expected_tables(self, salesforce_inventory):
        primary = next(
            ds for ds in salesforce_inventory.datasources
            if ds.joins
        )
        right_tables = {j.right_table for j in primary.joins}
        expected = {
            "Owned By", "Account", "Manager",
            "OpportunityLineItem", "OpportunityHistory", "OpportunityStage",
        }
        assert expected.issubset(right_tables), (
            f"Missing tables. Got: {right_tables}"
        )

    def test_all_joins_have_on_clause(self, salesforce_inventory):
        primary = next(
            ds for ds in salesforce_inventory.datasources
            if ds.joins
        )
        for j in primary.joins:
            assert j.on_clause, (
                f"Join {j.left_table!r}->{j.right_table!r} has empty on_clause"
            )

    def test_primary_table_is_opportunities(self, salesforce_inventory):
        primary = next(
            ds for ds in salesforce_inventory.datasources
            if ds.joins
        )
        assert primary.joins[-1].left_table == "Opportunities"
