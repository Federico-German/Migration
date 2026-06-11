"""Tests for dashboard LookML renderer (tasks 3.1, 4.1, 4.3).

RED phase: these tests must fail before implementation.
"""
from __future__ import annotations


# ---------------------------------------------------------------------------
# 3.1 RED: map_mark_type() mapping table
# ---------------------------------------------------------------------------

class TestMapMarkType:
    def test_bar_maps_to_looker_bar(self):
        from tableau_migrate.lookml.dashboard import map_mark_type
        viz_type, comment = map_mark_type("Bar")
        assert viz_type == "looker_bar"
        assert comment is None

    def test_line_maps_to_looker_line(self):
        from tableau_migrate.lookml.dashboard import map_mark_type
        viz_type, comment = map_mark_type("Line")
        assert viz_type == "looker_line"
        assert comment is None

    def test_area_maps_to_looker_area(self):
        from tableau_migrate.lookml.dashboard import map_mark_type
        viz_type, comment = map_mark_type("Area")
        assert viz_type == "looker_area"
        assert comment is None

    def test_pie_maps_to_looker_pie(self):
        from tableau_migrate.lookml.dashboard import map_mark_type
        viz_type, comment = map_mark_type("Pie")
        assert viz_type == "looker_pie"
        assert comment is None

    def test_square_maps_to_looker_grid(self):
        from tableau_migrate.lookml.dashboard import map_mark_type
        viz_type, comment = map_mark_type("Square")
        assert viz_type == "looker_grid"
        assert comment is None

    def test_circle_maps_to_looker_scatter(self):
        from tableau_migrate.lookml.dashboard import map_mark_type
        viz_type, comment = map_mark_type("Circle")
        assert viz_type == "looker_scatter"
        assert comment is None

    def test_text_maps_to_single_value(self):
        from tableau_migrate.lookml.dashboard import map_mark_type
        viz_type, comment = map_mark_type("Text")
        assert viz_type == "single_value"
        assert comment is None

    def test_map_maps_to_looker_map(self):
        from tableau_migrate.lookml.dashboard import map_mark_type
        viz_type, comment = map_mark_type("Map")
        assert viz_type == "looker_map"
        assert comment is None

    def test_automatic_falls_back_to_looker_column_with_comment(self):
        from tableau_migrate.lookml.dashboard import map_mark_type
        viz_type, comment = map_mark_type("Automatic")
        assert viz_type == "looker_column"
        assert comment is not None
        assert "Automatic" in comment

    def test_none_falls_back_to_looker_column_with_comment(self):
        from tableau_migrate.lookml.dashboard import map_mark_type
        viz_type, comment = map_mark_type(None)
        assert viz_type == "looker_column"
        assert comment is not None

    def test_mapping_is_case_insensitive(self):
        from tableau_migrate.lookml.dashboard import map_mark_type
        viz_type, _ = map_mark_type("bar")
        assert viz_type == "looker_bar"
        viz_type, _ = map_mark_type("PIE")
        assert viz_type == "looker_pie"

    def test_unknown_mark_falls_back_to_looker_column_with_comment(self):
        from tableau_migrate.lookml.dashboard import map_mark_type
        viz_type, comment = map_mark_type("Gantt Bar")
        assert viz_type == "looker_column"

    def test_polygon_maps_to_looker_map(self):
        from tableau_migrate.lookml.dashboard import map_mark_type
        viz_type, _ = map_mark_type("Polygon")
        assert viz_type == "looker_map"

    def test_shape_maps_to_looker_scatter(self):
        from tableau_migrate.lookml.dashboard import map_mark_type
        viz_type, _ = map_mark_type("Shape")
        assert viz_type == "looker_scatter"


# ---------------------------------------------------------------------------
# Helpers shared across render tests
# ---------------------------------------------------------------------------

def _make_layer(dashboards=None, worksheets=None, datasources=None):
    """Build a minimal NormalizedSemanticLayer for testing."""
    from tableau_migrate.semantic.models import (
        NormalizedSemanticLayer,
        NormalizedDashboard,
        NormalizedWorksheet,
        NormalizedDatasource,
        NormalizedField,
    )
    datasources = datasources or [
        NormalizedDatasource(
            id="ds-1",
            name="sales_data",
            label="Sales Data",
            fields=[
                NormalizedField(
                    id="f-1",
                    name="revenue",
                    label="Revenue",
                    role="measure",
                    original_tableau_name="[Revenue]",
                ),
                NormalizedField(
                    id="f-2",
                    name="region",
                    label="Region",
                    role="dimension",
                    original_tableau_name="[Region]",
                ),
                NormalizedField(
                    id="f-3",
                    name="date_param",
                    label="Date Param",
                    role=None,
                    is_parameter=True,
                    original_tableau_name="[Date Param]",
                ),
            ],
        )
    ]
    worksheets = worksheets or [
        NormalizedWorksheet(
            id="ws-1",
            name="revenue_by_region",
            label="Revenue by Region",
            datasource_name="sales_data",
            mark_type="Bar",
            used_field_names=["[Revenue]", "[Region]", "[Date Param]"],
        ),
    ]
    dashboards = dashboards or [
        NormalizedDashboard(
            id="db-1",
            name="sales_overview",
            label="Sales Overview",
            worksheet_names=["Revenue by Region"],
        ),
    ]
    return NormalizedSemanticLayer(
        id="layer-1",
        name="test",
        label="Test",
        dashboards=dashboards,
        worksheets=worksheets,
        datasources=datasources,
    )


# ---------------------------------------------------------------------------
# 4.1 RED: render_dashboard() produces correct structure
# ---------------------------------------------------------------------------

class TestRenderDashboard:
    def test_dashboard_block_contains_title(self):
        """Rendered output must contain the dashboard title."""
        from tableau_migrate.lookml.dashboard import render_dashboard
        layer = _make_layer()
        artifact = render_dashboard(
            layer.dashboards[0], layer.worksheets, layer.datasources
        )
        assert "Sales Overview" in artifact.content

    def test_dashboard_block_contains_name(self):
        """Rendered output must contain the normalized dashboard name."""
        from tableau_migrate.lookml.dashboard import render_dashboard
        layer = _make_layer()
        artifact = render_dashboard(
            layer.dashboards[0], layer.worksheets, layer.datasources
        )
        assert "sales_overview" in artifact.content

    def test_dashboard_layout_is_newspaper(self):
        """Rendered output must include layout: newspaper."""
        from tableau_migrate.lookml.dashboard import render_dashboard
        layer = _make_layer()
        artifact = render_dashboard(
            layer.dashboards[0], layer.worksheets, layer.datasources
        )
        assert "layout: newspaper" in artifact.content

    def test_element_has_correct_viz_type(self):
        """Element type must match worksheet mark_type mapping."""
        from tableau_migrate.lookml.dashboard import render_dashboard
        layer = _make_layer()
        artifact = render_dashboard(
            layer.dashboards[0], layer.worksheets, layer.datasources
        )
        assert "looker_bar" in artifact.content

    def test_element_references_model(self):
        """Each element must include model: migrated."""
        from tableau_migrate.lookml.dashboard import render_dashboard
        layer = _make_layer()
        artifact = render_dashboard(
            layer.dashboards[0], layer.worksheets, layer.datasources
        )
        assert "model: migrated" in artifact.content

    def test_element_references_correct_explore(self):
        """Element explore must match the worksheet datasource view name."""
        from tableau_migrate.lookml.dashboard import render_dashboard
        layer = _make_layer()
        artifact = render_dashboard(
            layer.dashboards[0], layer.worksheets, layer.datasources
        )
        assert "explore: sales_data" in artifact.content

    def test_element_name_is_normalized_worksheet_name(self):
        """Element name must be the normalized (snake_case) worksheet name."""
        from tableau_migrate.lookml.dashboard import render_dashboard
        layer = _make_layer()
        artifact = render_dashboard(
            layer.dashboards[0], layer.worksheets, layer.datasources
        )
        assert "revenue_by_region" in artifact.content

    def test_dashboard_with_three_worksheets_has_three_elements(self):
        """Dashboard with 3 worksheets must produce 3 elements."""
        from tableau_migrate.lookml.dashboard import render_dashboard
        from tableau_migrate.semantic.models import (
            NormalizedWorksheet,
            NormalizedDashboard,
            NormalizedDatasource,
        )
        ds = NormalizedDatasource(
            id="ds-1", name="ds1", label="DS1", fields=[]
        )
        ws_list = [
            NormalizedWorksheet(
                id=f"ws-{i}",
                name=f"sheet_{i}",
                label=f"Sheet {i}",
                datasource_name="ds1",
                mark_type="Bar",
                used_field_names=[],
            )
            for i in range(3)
        ]
        db = NormalizedDashboard(
            id="db-1",
            name="my_dash",
            label="My Dash",
            worksheet_names=["Sheet 0", "Sheet 1", "Sheet 2"],
        )
        artifact = render_dashboard(db, ws_list, [ds])
        assert artifact.content.count("- title:") == 3

    def test_empty_worksheet_list_produces_no_elements(self):
        """Dashboard with no worksheets must produce output with no elements."""
        from tableau_migrate.lookml.dashboard import render_dashboard
        from tableau_migrate.semantic.models import NormalizedDashboard
        db = NormalizedDashboard(
            id="db-1",
            name="empty_dash",
            label="Empty Dash",
            worksheet_names=[],
        )
        artifact = render_dashboard(db, [], [])
        assert "- title:" not in artifact.content

    def test_unknown_worksheet_skipped_with_warning(self):
        """Worksheet name not in normalized list must be skipped."""
        from tableau_migrate.lookml.dashboard import render_dashboard
        from tableau_migrate.semantic.models import NormalizedDashboard
        db = NormalizedDashboard(
            id="db-1",
            name="my_dash",
            label="My Dash",
            worksheet_names=["Ghost Sheet"],
        )
        artifact = render_dashboard(db, [], [])
        assert "- title:" not in artifact.content
        assert len(artifact.warnings) > 0


# ---------------------------------------------------------------------------
# 4.3 RED: field reference resolution in elements
# ---------------------------------------------------------------------------

class TestFieldResolution:
    def test_bracket_fields_resolved_to_qualified_names(self):
        """[Revenue] must appear as sales_data.revenue in element fields."""
        from tableau_migrate.lookml.dashboard import render_dashboard
        layer = _make_layer()
        artifact = render_dashboard(
            layer.dashboards[0], layer.worksheets, layer.datasources
        )
        assert "sales_data.revenue" in artifact.content

    def test_parameter_fields_excluded_from_element_fields(self):
        """Parameter fields must not appear in dashboard element fields."""
        from tableau_migrate.lookml.dashboard import render_dashboard
        layer = _make_layer()
        artifact = render_dashboard(
            layer.dashboards[0], layer.worksheets, layer.datasources
        )
        assert "date_param" not in artifact.content
