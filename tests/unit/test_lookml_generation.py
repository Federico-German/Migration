"""RED tests for LookML generation (tasks 10.1-10.9)."""

import pytest


def _make_simple_normalized(simple_workbook_path):
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory
    doc = load_workbook(simple_workbook_path)
    inv = extract_inventory(doc)
    return normalize_inventory(inv)


# ---------------------------------------------------------------------------
# 10.1  Table-like data source produces a *.view.lkml with sql_table_name
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_datasource_produces_view_with_sql_table_name(simple_workbook_path):
    """10.1 A data source produces a view file containing sql_table_name."""
    from tableau_migrate.lookml.renderer import render_view

    normalized = _make_simple_normalized(simple_workbook_path)
    ds = normalized.datasources[0]
    artifact = render_view(ds)

    assert artifact is not None
    assert "view:" in artifact.content
    assert "sql_table_name" in artifact.content


# ---------------------------------------------------------------------------
# 10.2  dimension/measure/date fields produce the right LookML block types
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_dimension_field_produces_dimension_block(simple_workbook_path):
    """10.2a A dimension field produces a 'dimension:' block."""
    from tableau_migrate.lookml.renderer import render_view

    normalized = _make_simple_normalized(simple_workbook_path)
    ds = normalized.datasources[0]
    artifact = render_view(ds)

    assert "dimension:" in artifact.content


@pytest.mark.unit
def test_measure_field_produces_measure_block(simple_workbook_path):
    """10.2b A measure field produces a 'measure:' block."""
    from tableau_migrate.lookml.renderer import render_view

    normalized = _make_simple_normalized(simple_workbook_path)
    ds = normalized.datasources[0]
    artifact = render_view(ds)

    assert "measure:" in artifact.content


@pytest.mark.unit
def test_date_field_produces_dimension_group_block(simple_workbook_path):
    """10.2c A date field produces a 'dimension_group:' block of type: time."""
    from tableau_migrate.lookml.renderer import render_view

    normalized = _make_simple_normalized(simple_workbook_path)
    ds = normalized.datasources[0]
    artifact = render_view(ds)

    assert "dimension_group:" in artifact.content
    assert "type: time" in artifact.content
    assert "timeframes:" in artifact.content


# ---------------------------------------------------------------------------
# 10.3  Supported calculated_measure produces measure: with sql:
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_calculated_measure_produces_measure_with_sql():
    """10.3 Supported calculated_measure produces measure: with sql: candidate."""
    from tableau_migrate.semantic.models import NormalizedField, NormalizedDatasource
    from tableau_migrate.lookml.renderer import render_view

    calc_field = NormalizedField(
        id="field_profit_ratio",
        name="profit_ratio",
        label="Profit Ratio",
        datatype="real",
        role="measure",
        formula="SUM([Profit]) / SUM([Sales])",
        referenced_fields=["[Profit]", "[Sales]"],
    )
    ds = NormalizedDatasource(
        id="datasource_superstore",
        name="superstore",
        label="Sample Superstore",
        fields=[calc_field],
    )
    artifact = render_view(ds)

    assert "measure:" in artifact.content
    assert "sql:" in artifact.content


# ---------------------------------------------------------------------------
# 10.4  Unsupported/needs_human_review fields not emitted as LookML
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_unsupported_fields_not_emitted_as_lookml():
    """10.4 Fields classified unsupported/needs_human_review are excluded."""
    from tableau_migrate.semantic.models import NormalizedField, NormalizedDatasource
    from tableau_migrate.lookml.renderer import render_view

    unsupported_field = NormalizedField(
        id="field_running_total",
        name="running_total_sales",
        label="Running Total Sales",
        datatype="real",
        role="measure",
        formula="RUNNING_TOTAL(SUM([Sales]))",
    )
    ds = NormalizedDatasource(
        id="datasource_superstore",
        name="superstore",
        label="Sample Superstore",
        fields=[unsupported_field],
    )
    artifact = render_view(ds)

    assert "running_total_sales" not in artifact.content
    assert len(artifact.excluded_fields) >= 1
    assert any("running_total_sales" in f for f in artifact.excluded_fields)


# ---------------------------------------------------------------------------
# 10.5  Every generated LookML object carries the original Tableau name
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_generated_lookml_carries_original_label(simple_workbook_path):
    """10.5 Generated LookML objects include label: with original Tableau name."""
    from tableau_migrate.lookml.renderer import render_view

    normalized = _make_simple_normalized(simple_workbook_path)
    ds = normalized.datasources[0]
    artifact = render_view(ds)

    assert "label:" in artifact.content


# ---------------------------------------------------------------------------
# 10.6  Output structure includes model file and views/*.view.lkml
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_lookml_writer_creates_model_and_view_files(simple_workbook_path, tmp_path):
    """10.6 Writer produces model file and view files under correct paths."""
    from tableau_migrate.lookml.writer import write_lookml_project

    normalized = _make_simple_normalized(simple_workbook_path)
    write_lookml_project(normalized, output_dir=tmp_path)

    model_file = tmp_path / "lookml" / "models" / "migrated.model.lkml"
    assert model_file.exists(), f"Model file missing: {model_file}"

    views_dir = tmp_path / "lookml" / "views"
    view_files = list(views_dir.glob("*.view.lkml"))
    assert len(view_files) >= 1, "No view files generated"


# ---------------------------------------------------------------------------
# 10.7  Duplicate identifiers resolved deterministically
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_duplicate_identifiers_resolved_deterministically():
    """10.7 Duplicate field identifiers are resolved, not silently duplicated."""
    from tableau_migrate.semantic.models import NormalizedField, NormalizedDatasource
    from tableau_migrate.lookml.renderer import render_view

    field_a = NormalizedField(
        id="field_a1",
        name="sales",
        label="Sales",
        datatype="real",
        role="measure",
    )
    field_b = NormalizedField(
        id="field_a2",
        name="sales_2",
        label="Sales (Duplicate)",
        datatype="real",
        role="measure",
    )
    ds = NormalizedDatasource(
        id="datasource_test",
        name="test_ds",
        label="Test DS",
        fields=[field_a, field_b],
    )
    artifact = render_view(ds)
    # Both identifiers must appear and be distinct
    assert "sales" in artifact.content
    assert "sales_2" in artifact.content or artifact.content.count(
        "measure:") == 2


# ---------------------------------------------------------------------------
# 10.8  LookML generation is byte-identical across two runs
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_lookml_generation_is_deterministic(simple_workbook_path):
    """10.8 Two renders of the same datasource produce byte-identical output."""
    from tableau_migrate.lookml.renderer import render_view

    normalized = _make_simple_normalized(simple_workbook_path)
    ds = normalized.datasources[0]
    a1 = render_view(ds)
    a2 = render_view(ds)

    assert a1.content == a2.content


# ---------------------------------------------------------------------------
# 10.9  LookML generation never invokes the OpenAI mock
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_lookml_generation_never_calls_openai(
    simple_workbook_path, openai_mock_that_fails, monkeypatch
):
    """10.9 LookML renderer must not call the OpenAI provider."""
    import tableau_migrate.lookml.renderer as renderer_module
    monkeypatch.setattr(
        renderer_module, "_llm_provider", openai_mock_that_fails, raising=False
    )

    from tableau_migrate.lookml.renderer import render_view

    normalized = _make_simple_normalized(simple_workbook_path)
    ds = normalized.datasources[0]
    artifact = render_view(ds)
    assert artifact is not None
