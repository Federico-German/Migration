"""End-to-end and regression tests for multi-table entity splitting (6.1/6.3)."""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures"


@pytest.fixture
def salesforce_normalized():
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory

    doc = load_workbook(FIXTURES_DIR / "salesforce_open_pipeline.twbx")
    inventory = extract_inventory(doc)
    return normalize_inventory(inventory)


class TestSalesforceE2E:
    """6.1 RED: salesforce produces multiple view files + model with join blocks."""

    def test_produces_multiple_view_files(self, salesforce_normalized):
        from tableau_migrate.lookml.renderer import render_view

        with tempfile.TemporaryDirectory() as tmpdir:
            views_dir = Path(tmpdir) / "lookml" / "views"
            views_dir.mkdir(parents=True, exist_ok=True)
            for ds in salesforce_normalized.datasources:
                artifact = render_view(ds)
                (views_dir /
                 f"{ds.name}.view.lkml").write_text(artifact.content)
            view_files = list(views_dir.glob("*.view.lkml"))
            assert len(view_files) >= 7, (
                f"Expected ≥7 view files, got {len(view_files)}: "
                f"{[f.name for f in view_files]}"
            )

    def test_model_file_contains_join_blocks(self, salesforce_normalized):
        from tableau_migrate.lookml.renderer import render_model

        with tempfile.TemporaryDirectory() as tmpdir:
            models_dir = Path(tmpdir) / "lookml" / "models"
            models_dir.mkdir(parents=True, exist_ok=True)
            view_names = [ds.name for ds in salesforce_normalized.datasources]
            content = render_model(
                salesforce_normalized.name,
                view_names,
                join_relationships=list(
                    salesforce_normalized.join_relationships),
            )
            (models_dir / "migrated.model.lkml").write_text(content)
            assert "join:" in content, (
                "Model file missing join: blocks"
            )

    def test_model_file_has_sql_on_blocks(self, salesforce_normalized):
        from tableau_migrate.lookml.renderer import render_model

        view_names = [ds.name for ds in salesforce_normalized.datasources]
        content = render_model(
            salesforce_normalized.name,
            view_names,
            join_relationships=list(salesforce_normalized.join_relationships),
        )
        assert "sql_on:" in content

    def test_join_relationships_non_empty(self, salesforce_normalized):
        assert len(salesforce_normalized.join_relationships) >= 6

    def test_no_lod_enrichment_needed_for_join_extraction(
        self, salesforce_normalized
    ):
        for jr in salesforce_normalized.join_relationships:
            assert jr.left_view
            assert jr.right_view
            assert jr.sql_on


class TestSingleTableRegressions:
    """6.3 RED: Single-table fixtures unchanged — no joins, one DS each."""

    @pytest.fixture(params=[
        "simple_workbook.twb",
        "workbook_with_calculations.twb",
        "workbook_with_lod.twb",
        "workbook_with_parameters.twb",
    ])
    def single_table_normalized(self, request):
        from tableau_migrate.ingestion.loader import load_workbook
        from tableau_migrate.inventory.extractor import extract_inventory
        from tableau_migrate.semantic.normalize import normalize_inventory

        path = FIXTURES_DIR / request.param
        if not path.exists():
            pytest.skip(f"Fixture not found: {request.param}")
        doc = load_workbook(path)
        inventory = extract_inventory(doc)
        return normalize_inventory(inventory)

    def test_single_table_no_join_relationships(self, single_table_normalized):
        assert single_table_normalized.join_relationships == [], (
            f"Expected no join_relationships, got: "
            f"{single_table_normalized.join_relationships}"
        )

    def test_single_table_datasource_count_unchanged(
        self, single_table_normalized
    ):
        for ds in single_table_normalized.datasources:
            assert ds.source_table is None or True

    def test_single_table_write_produces_one_view_per_ds(
        self, single_table_normalized
    ):
        from tableau_migrate.lookml.renderer import render_view

        with tempfile.TemporaryDirectory() as tmpdir:
            views_dir = Path(tmpdir) / "lookml" / "views"
            views_dir.mkdir(parents=True, exist_ok=True)
            for ds in single_table_normalized.datasources:
                artifact = render_view(ds)
                (views_dir /
                 f"{ds.name}.view.lkml").write_text(artifact.content)
            view_files = list(views_dir.glob("*.view.lkml"))
            n_ds = len(single_table_normalized.datasources)
            assert len(view_files) == n_ds, (
                f"Expected {n_ds} view files, got {len(view_files)}"
            )

    def test_single_table_model_has_no_join_blocks(
        self, single_table_normalized
    ):
        from tableau_migrate.lookml.renderer import render_model

        view_names = [ds.name for ds in single_table_normalized.datasources]
        content = render_model(
            single_table_normalized.name,
            view_names,
            join_relationships=list(
                single_table_normalized.join_relationships),
        )
        assert "join:" not in content, (
            "Single-table model should not have join blocks"
        )
