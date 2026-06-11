"""Integration tests for dashboard LookML generation (task 6.1).

RED phase: must fail before all prior implementations are in place.
"""
from __future__ import annotations

import pytest


@pytest.mark.unit
def test_hr_fixture_produces_dashboard_lkml_file(tmp_path):
    """6.1 Full pipeline on HR Attrition must write a .dashboard.lkml file."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory
    from tableau_migrate.lookml.writer import write_lookml_project

    doc = load_workbook("tests/fixtures/HR Attrition Analysis.twbx")
    inv = extract_inventory(doc)
    normalized = normalize_inventory(inv)

    write_lookml_project(normalized, tmp_path)

    dashboards_dir = tmp_path / "lookml" / "dashboards"
    assert dashboards_dir.exists(), "dashboards/ must be created for HR fixture"

    dashboard_files = list(dashboards_dir.glob("*.dashboard.lkml"))
    assert len(dashboard_files) == 1, (
        f"Expected 1 dashboard file, found {len(dashboard_files)}"
    )


@pytest.mark.unit
def test_hr_fixture_dashboard_has_seven_elements(tmp_path):
    """6.1 HR dashboard must contain 7 worksheet elements."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory
    from tableau_migrate.lookml.writer import write_lookml_project

    doc = load_workbook("tests/fixtures/HR Attrition Analysis.twbx")
    inv = extract_inventory(doc)
    normalized = normalize_inventory(inv)

    write_lookml_project(normalized, tmp_path)

    db_files = list(
        (tmp_path / "lookml" / "dashboards").glob("*.dashboard.lkml")
    )
    content = db_files[0].read_text()

    element_count = content.count("- title:")
    assert element_count == 7, (
        f"Expected 7 elements, found {element_count}"
    )


@pytest.mark.unit
def test_hr_fixture_dashboard_contains_known_viz_types(tmp_path):
    """6.1 HR dashboard must contain looker_bar, looker_pie, looker_area,
    and looker_grid from the mark type mapping."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory
    from tableau_migrate.lookml.writer import write_lookml_project

    doc = load_workbook("tests/fixtures/HR Attrition Analysis.twbx")
    inv = extract_inventory(doc)
    normalized = normalize_inventory(inv)

    write_lookml_project(normalized, tmp_path)

    db_files = list(
        (tmp_path / "lookml" / "dashboards").glob("*.dashboard.lkml")
    )
    content = db_files[0].read_text()

    assert "looker_bar" in content, "Expected looker_bar for Bar mark type"
    assert "looker_pie" in content, "Expected looker_pie for Pie mark type"
    assert "looker_area" in content, "Expected looker_area for Area mark type"
    assert "looker_grid" in content, "Expected looker_grid for Square mark type"


@pytest.mark.unit
def test_hr_fixture_views_still_generated(tmp_path):
    """6.3 Existing view/model generation must not regress."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory
    from tableau_migrate.lookml.writer import write_lookml_project

    doc = load_workbook("tests/fixtures/HR Attrition Analysis.twbx")
    inv = extract_inventory(doc)
    normalized = normalize_inventory(inv)

    write_lookml_project(normalized, tmp_path)

    views_dir = tmp_path / "lookml" / "views"
    assert views_dir.exists()
    view_files = list(views_dir.glob("*.view.lkml"))
    assert len(view_files) > 0, "Views must still be generated"

    model_file = tmp_path / "lookml" / "models" / "migrated.model.lkml"
    assert model_file.exists(), "Model file must still be generated"
