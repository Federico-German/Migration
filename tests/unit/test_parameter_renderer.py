"""Tests for parameter rendering in lookml/renderer.py (tasks 6.1, 6.3, 6.5)."""
from tableau_migrate.lookml.renderer import (
    _render_parameter,
    _tableau_refs_to_lookml,
    render_view,
)
from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField


def _make_param_field(**kwargs) -> NormalizedField:
    defaults = dict(
        id="p1",
        name="sales_threshold",
        label="Sales Threshold",
        datatype="integer",
        is_parameter=True,
        param_domain_type="range",
        param_default_value="500",
    )
    defaults.update(kwargs)
    return NormalizedField(**defaults)


# ---------------------------------------------------------------------------
# 6.1 Tests for _render_parameter()
# ---------------------------------------------------------------------------

class TestRenderParameter:
    def test_integer_range_emits_number_type(self):
        f = _make_param_field(
            datatype="integer",
            param_domain_type="range",
            param_default_value="500",
        )
        lines = _render_parameter(f)
        content = "\n".join(lines)
        assert "parameter: sales_threshold {" in content
        assert "type: number" in content
        assert "default_value: \"500\"" in content

    def test_string_list_emits_string_type_and_allowed_values(self):
        f = _make_param_field(
            id="p2",
            name="select_region",
            label="Select Region",
            datatype="string",
            param_domain_type="list",
            param_default_value="East",
            param_allowed_values=["East", "West", "South", "North"],
        )
        lines = _render_parameter(f)
        content = "\n".join(lines)
        assert "parameter: select_region {" in content
        assert "type: string" in content
        assert "allowed_value: {" in content
        assert "East" in content
        assert "West" in content

    def test_date_emits_date_type(self):
        f = _make_param_field(
            id="p3",
            name="start_date",
            label="Start Date",
            datatype="date",
            param_domain_type="range",
            param_default_value="2020-01-01",
        )
        lines = _render_parameter(f)
        content = "\n".join(lines)
        assert "type: date" in content

    def test_real_emits_number_type(self):
        f = _make_param_field(
            datatype="real",
            param_domain_type="range",
            param_default_value="1.5",
        )
        lines = _render_parameter(f)
        assert "type: number" in "\n".join(lines)

    def test_parameter_block_has_closing_brace(self):
        f = _make_param_field()
        lines = _render_parameter(f)
        assert lines[-1] == "  }"


# ---------------------------------------------------------------------------
# 6.3 Tests for _tableau_refs_to_lookml() liquid protection
# ---------------------------------------------------------------------------

class TestTableauRefsToLookmlLiquidProtection:
    def test_liquid_tag_preserved(self):
        sql = "{% parameter sales_threshold %}"
        result = _tableau_refs_to_lookml(sql)
        assert result == "{% parameter sales_threshold %}"

    def test_bare_column_ref_still_converted(self):
        sql = "sales >= 100"
        result = _tableau_refs_to_lookml(sql)
        assert "${sales}" in result

    def test_mixed_liquid_and_column_refs(self):
        sql = "sales >= {% parameter sales_threshold %}"
        result = _tableau_refs_to_lookml(sql)
        assert "{% parameter sales_threshold %}" in result
        assert "${sales}" in result

    def test_multiple_liquid_tags_preserved(self):
        sql = "{% parameter a %} + {% parameter b %}"
        result = _tableau_refs_to_lookml(sql)
        assert "{% parameter a %}" in result
        assert "{% parameter b %}" in result

    def test_no_liquid_converts_normally(self):
        sql = "sales + profit"
        result = _tableau_refs_to_lookml(sql)
        assert "${sales}" in result
        assert "${profit}" in result


# ---------------------------------------------------------------------------
# 6.5 Tests for render_view() with parameter fields
# ---------------------------------------------------------------------------

class TestRenderViewWithParameters:
    def _make_ds(self, fields):
        return NormalizedDatasource(
            id="ds1",
            name="salesdata",
            label="Sales Data",
            fields=fields,
        )

    def test_parameter_block_rendered_in_view(self):
        param_f = _make_param_field()
        ds = self._make_ds([param_f])
        artifact = render_view(ds)
        assert "parameter: sales_threshold {" in artifact.content

    def test_parameter_appears_before_dimensions(self):
        param_f = _make_param_field()
        dim_f = NormalizedField(
            id="d1",
            name="region",
            label="Region",
            datatype="string",
            role="dimension",
        )
        ds = self._make_ds([param_f, dim_f])
        artifact = render_view(ds)
        param_pos = artifact.content.index("parameter: sales_threshold")
        dim_pos = artifact.content.index("dimension: region")
        assert param_pos < dim_pos

    def test_parameter_not_in_excluded_fields(self):
        param_f = _make_param_field()
        ds = self._make_ds([param_f])
        artifact = render_view(ds)
        assert "sales_threshold" not in artifact.excluded_fields

    def test_parameter_only_view_omits_sql_table_name(self):
        param_f = _make_param_field()
        ds = self._make_ds([param_f])
        artifact = render_view(ds)
        assert "sql_table_name" not in artifact.content

    def test_mixed_view_includes_sql_table_name(self):
        param_f = _make_param_field()
        dim_f = NormalizedField(
            id="d1",
            name="sales",
            label="Sales",
            datatype="real",
            role="measure",
        )
        ds = self._make_ds([param_f, dim_f])
        artifact = render_view(ds)
        assert "sql_table_name" in artifact.content

    def test_regular_field_excluded_when_unsupported_not_affected(self):
        param_f = _make_param_field()
        dim_f = NormalizedField(
            id="d1",
            name="sales",
            label="Sales",
            datatype="real",
            role="measure",
        )
        ds = self._make_ds([param_f, dim_f])
        artifact = render_view(ds)
        assert "sales_threshold" not in artifact.excluded_fields
        assert "measure: sales" in artifact.content
