"""Tests for LOD/derived_table handling in the deterministic renderer (tasks 4.1, 4.2)."""
import pytest


def _make_ds_with_lod_field(formula: str):
    """Build a NormalizedDatasource with a single calculated field with the given formula."""
    from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

    field = NormalizedField(
        id="f_lod",
        name="lod_field",
        label="LOD Field",
        datatype="real",
        role="measure",
        formula=formula,
    )
    return NormalizedDatasource(
        id="ds_lod",
        name="lod_ds",
        label="LOD DS",
        table_name="lod_ds",
        fields=[field],
    )


def _make_ds_with_regular_field():
    """Build a NormalizedDatasource with a regular non-LOD field."""
    from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

    field = NormalizedField(
        id="f_regular",
        name="sales",
        label="Sales",
        datatype="real",
        role="measure",
    )
    return NormalizedDatasource(
        id="ds_regular",
        name="regular_ds",
        label="Regular DS",
        table_name="regular_ds",
        fields=[field],
    )


# ---------------------------------------------------------------------------
# Task 4.1: Field with derived_table lookml_type (LOD formula) → excluded
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_fixed_lod_field_excluded_from_render_view():
    """FIXED LOD field (formula matches _LOD_RE) → excluded from render_view() output."""
    from tableau_migrate.lookml.renderer import render_view

    ds = _make_ds_with_lod_field("{FIXED [Customer ID] : SUM([Sales])}")
    artifact = render_view(ds)

    assert "lod_field" not in artifact.content
    assert "lod_field" in artifact.excluded_fields


@pytest.mark.unit
def test_include_lod_field_excluded_from_render_view():
    """INCLUDE LOD field → excluded from render_view() output."""
    from tableau_migrate.lookml.renderer import render_view

    ds = _make_ds_with_lod_field("{INCLUDE [Order ID] : SUM([Sales])}")
    artifact = render_view(ds)

    assert "lod_field" not in artifact.content
    assert "lod_field" in artifact.excluded_fields


@pytest.mark.unit
def test_exclude_lod_field_excluded_from_render_view():
    """EXCLUDE LOD field → excluded from render_view() output."""
    from tableau_migrate.lookml.renderer import render_view

    ds = _make_ds_with_lod_field("{EXCLUDE [Category] : AVG([Discount])}")
    artifact = render_view(ds)

    assert "lod_field" not in artifact.content
    assert "lod_field" in artifact.excluded_fields


@pytest.mark.unit
def test_embedded_lod_field_excluded_from_render_view():
    """LOD embedded in larger formula → excluded."""
    from tableau_migrate.lookml.renderer import render_view

    ds = _make_ds_with_lod_field(
        "SUM([Sales]) / {FIXED [Region] : SUM([Sales])}")
    artifact = render_view(ds)

    assert "lod_field" not in artifact.content
    assert "lod_field" in artifact.excluded_fields


# ---------------------------------------------------------------------------
# Task 4.2: Existing unsupported behavior still works
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_table_calc_field_still_excluded():
    """Table calc field → still excluded (existing behavior unchanged)."""
    from tableau_migrate.lookml.renderer import render_view
    from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

    field = NormalizedField(
        id="f_tc",
        name="running_total",
        label="Running Total",
        datatype="real",
        role="measure",
        formula="RUNNING_TOTAL(SUM([Sales]))",
    )
    ds = NormalizedDatasource(
        id="ds_tc", name="tc_ds", label="TC DS",
        table_name="tc_ds", fields=[field],
    )
    artifact = render_view(ds)

    assert "running_total" not in artifact.content
    assert "running_total" in artifact.excluded_fields


@pytest.mark.unit
def test_non_lod_field_not_excluded():
    """Non-LOD, non-table-calc field → NOT excluded."""
    from tableau_migrate.lookml.renderer import render_view

    ds = _make_ds_with_regular_field()
    artifact = render_view(ds)

    assert "sales" in artifact.content
    assert "sales" not in artifact.excluded_fields


# ---------------------------------------------------------------------------
# Task 3.1/3.2/3.3: Custom SQL datasource renders derived_table block
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_custom_sql_datasource_renders_derived_table():
    """Custom SQL datasource emits derived_table block, not sql_table_name."""
    from tableau_migrate.semantic.models import NormalizedDatasource
    from tableau_migrate.lookml.renderer import render_view

    ds = NormalizedDatasource(
        id="ds_csql",
        name="custom_orders",
        label="Custom Orders",
        custom_sql="SELECT * FROM orders WHERE active = 1",
    )
    artifact = render_view(ds)

    assert "derived_table: {" in artifact.content
    assert "SELECT * FROM orders WHERE active = 1" in artifact.content
    assert "sql_table_name:" not in artifact.content


@pytest.mark.unit
def test_regular_datasource_still_renders_sql_table_name():
    """Regular (non-custom-SQL) datasource still emits sql_table_name."""
    from tableau_migrate.semantic.models import NormalizedDatasource
    from tableau_migrate.lookml.renderer import render_view

    ds = NormalizedDatasource(
        id="ds_reg",
        name="orders",
        label="Orders",
        table_name="ORDERS",
    )
    artifact = render_view(ds)

    assert "sql_table_name:" in artifact.content
    assert "derived_table:" not in artifact.content


@pytest.mark.unit
def test_custom_sql_view_fields_use_table_refs():
    """Fields in a custom SQL view still use ${TABLE}.field_name refs."""
    from tableau_migrate.semantic.models import (
        NormalizedDatasource, NormalizedField,
    )
    from tableau_migrate.lookml.renderer import render_view

    field = NormalizedField(
        id="f_id",
        name="customer_id",
        label="Customer ID",
        datatype="string",
        role="dimension",
    )
    ds = NormalizedDatasource(
        id="ds_csql",
        name="custom_orders",
        label="Custom Orders",
        custom_sql="SELECT * FROM orders",
        fields=[field],
    )
    artifact = render_view(ds)

    assert "${TABLE}.customer_id" in artifact.content
