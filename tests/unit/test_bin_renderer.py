"""Tests for bin field rendering in LookML renderer (tasks 4.7, 4.8).

RED phase: must fail before implementation.
"""
from __future__ import annotations

from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField


def _make_ds_with_fields(*fields: NormalizedField) -> NormalizedDatasource:
    return NormalizedDatasource(
        id="ds_hr",
        name="hr_data",
        label="HR Data",
        table_name="hr_data",
        fields=list(fields),
    )


def _static_bin_field() -> NormalizedField:
    return NormalizedField(
        id="field_bin_income",
        name="monthly_income_bin",
        label="Monthly Income (bin)",
        datatype="integer",
        role="dimension",
        formula="[MonthlyIncome]",
        calculation_class="bin",
        bin_size=5297.0,
        bin_peg=0.0,
    )


def _dynamic_bin_field() -> NormalizedField:
    return NormalizedField(
        id="field_bin_age",
        name="age_bin",
        label="Age (bin)",
        datatype="integer",
        role="dimension",
        formula="[Age]",
        calculation_class="bin",
        bin_size_parameter="age_bin_parameter",
    )


def _param_field() -> NormalizedField:
    return NormalizedField(
        id="field_param",
        name="age_bin_parameter",
        label="Age (bin) Parameter",
        datatype="integer",
        is_parameter=True,
        param_domain_type="range",
        param_default_value="10",
    )


# ---------------------------------------------------------------------------
# 4.7 RED: static bin renders as dimension with type: tier
# ---------------------------------------------------------------------------

class TestStaticBinRendering:
    def test_static_bin_produces_tier_dimension(self):
        """Static bin field must render as 'dimension' with 'type: tier'."""
        from tableau_migrate.lookml.renderer import render_view

        ds = _make_ds_with_fields(_static_bin_field())
        artifact = render_view(ds)

        assert "dimension: monthly_income_bin {" in artifact.content
        assert "type: tier" in artifact.content

    def test_static_bin_has_tiers_block(self):
        """Static bin must include a 'tiers:' block with numeric values."""
        from tableau_migrate.lookml.renderer import render_view

        ds = _make_ds_with_fields(_static_bin_field())
        artifact = render_view(ds)

        assert "tiers: [" in artifact.content

    def test_static_bin_not_excluded(self):
        """Static bin field must NOT be in excluded_fields."""
        from tableau_migrate.lookml.renderer import render_view

        ds = _make_ds_with_fields(_static_bin_field())
        artifact = render_view(ds)

        assert "monthly_income_bin" not in artifact.excluded_fields

    def test_static_bin_has_style_integer(self):
        """Static bin dimension must declare 'style: integer'."""
        from tableau_migrate.lookml.renderer import render_view

        ds = _make_ds_with_fields(_static_bin_field())
        artifact = render_view(ds)

        assert "style: integer" in artifact.content

    def test_static_bin_sql_uses_formula_not_name_strip(self):
        """Static bin SQL must derive source col from formula, not name-strip.

        monthly_income_bin has formula '[MonthlyIncome]' → SQL must reference
        monthlyincome, NOT monthly_income (the name-minus-_bin result).
        """
        from tableau_migrate.lookml.renderer import render_view

        ds = _make_ds_with_fields(_static_bin_field())
        artifact = render_view(ds)

        assert "monthlyincome" in artifact.content
        assert "monthly_income ;;" not in artifact.content


# ---------------------------------------------------------------------------
# 4.8 RED: dynamic bin renders as dimension with liquid SQL
# ---------------------------------------------------------------------------

class TestDynamicBinRendering:
    def test_dynamic_bin_produces_number_dimension(self):
        """Dynamic bin field must render as 'dimension' with 'type: number'."""
        from tableau_migrate.lookml.renderer import render_view

        ds = _make_ds_with_fields(_dynamic_bin_field(), _param_field())
        artifact = render_view(ds)

        assert "dimension: age_bin {" in artifact.content
        assert "type: number" in artifact.content

    def test_dynamic_bin_sql_uses_floor_and_parameter(self):
        """Dynamic bin SQL must contain FLOOR and {%parameter...%} liquid tag."""
        from tableau_migrate.lookml.renderer import render_view

        ds = _make_ds_with_fields(_dynamic_bin_field(), _param_field())
        artifact = render_view(ds)

        assert "FLOOR" in artifact.content
        assert "{% parameter" in artifact.content

    def test_dynamic_bin_not_excluded(self):
        """Dynamic bin field must NOT be in excluded_fields."""
        from tableau_migrate.lookml.renderer import render_view

        ds = _make_ds_with_fields(_dynamic_bin_field(), _param_field())
        artifact = render_view(ds)

        assert "age_bin" not in artifact.excluded_fields
