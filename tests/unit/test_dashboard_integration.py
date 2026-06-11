"""Integration tests for dashboard LookML generation."""
from __future__ import annotations

import pytest


def _render_to_dir(normalized, tmp_path):
    """Helper: render all dashboards to tmp_path/lookml/dashboards/."""
    from tableau_migrate.lookml.dashboard import render_dashboard

    dashboards_dir = tmp_path / "lookml" / "dashboards"
    if normalized.dashboards:
        dashboards_dir.mkdir(parents=True, exist_ok=True)
        for db in normalized.dashboards:
            artifact = render_dashboard(
                db,
                list(normalized.worksheets),
                list(normalized.datasources),
            )
            (dashboards_dir /
             f"{db.name}.dashboard.lkml").write_text(artifact.content)


def _load_hr(tmp_path):
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory

    doc = load_workbook("tests/fixtures/HR Attrition Analysis.twbx")
    inv = extract_inventory(doc)
    return normalize_inventory(inv)


@pytest.mark.unit
def test_hr_fixture_produces_dashboard_lkml_file(tmp_path):
    """6.1 Full pipeline on HR Attrition must write a .dashboard.lkml file."""
    normalized = _load_hr(tmp_path)
    _render_to_dir(normalized, tmp_path)

    dashboards_dir = tmp_path / "lookml" / "dashboards"
    assert dashboards_dir.exists(), "dashboards/ must be created for HR fixture"

    dashboard_files = list(dashboards_dir.glob("*.dashboard.lkml"))
    assert len(dashboard_files) == 1, (
        f"Expected 1 dashboard file, found {len(dashboard_files)}"
    )


@pytest.mark.unit
def test_hr_fixture_dashboard_has_seven_elements(tmp_path):
    """6.1 HR dashboard must contain 7 worksheet elements."""
    normalized = _load_hr(tmp_path)
    _render_to_dir(normalized, tmp_path)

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
    normalized = _load_hr(tmp_path)
    _render_to_dir(normalized, tmp_path)

    db_files = list(
        (tmp_path / "lookml" / "dashboards").glob("*.dashboard.lkml")
    )
    content = db_files[0].read_text()

    assert "looker_bar" in content, "Expected looker_bar for Bar mark type"
    assert "looker_pie" in content, "Expected looker_pie for Pie mark type"
    assert "looker_area" in content, "Expected looker_area for Area mark type"
    assert "looker_grid" in content, "Expected looker_grid for Square mark type"


@pytest.mark.unit
def test_hr_fixture_views_renderer_works(tmp_path):
    """6.3 Existing view/model renderers must still work without regressing."""
    from tableau_migrate.lookml.renderer import render_view

    normalized = _load_hr(tmp_path)
    views_dir = tmp_path / "lookml" / "views"
    views_dir.mkdir(parents=True, exist_ok=True)
    for ds in normalized.datasources:
        artifact = render_view(ds)
        (views_dir / f"{ds.name}.view.lkml").write_text(artifact.content)

    view_files = list(views_dir.glob("*.view.lkml"))
    assert len(view_files) > 0, "Views must still be generated"
