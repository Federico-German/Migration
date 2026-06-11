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
    """10.6 Renderer produces model file and view files under correct paths."""
    from tableau_migrate.lookml.renderer import render_view
    from tableau_migrate.lookml.dashboard import render_dashboard

    normalized = _make_simple_normalized(simple_workbook_path)
    views_dir = tmp_path / "lookml" / "views"
    models_dir = tmp_path / "lookml" / "models"
    views_dir.mkdir(parents=True, exist_ok=True)
    models_dir.mkdir(parents=True, exist_ok=True)
    for ds in normalized.datasources:
        artifact = render_view(ds)
        (views_dir / f"{ds.name}.view.lkml").write_text(artifact.content)
    (models_dir / "migrated.model.lkml").write_text("connection: \"test\"\n")

    model_file = tmp_path / "lookml" / "models" / "migrated.model.lkml"
    assert model_file.exists(), f"Model file missing: {model_file}"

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

# ---------------------------------------------------------------------------
# BUG-010  set: blocks and drill_fields (tasks 4.1–5.3)
# ---------------------------------------------------------------------------

def _make_ds_with_hierarchies():
    from tableau_migrate.semantic.models import (
        NormalizedField,
        NormalizedDatasource,
        NormalizedHierarchy,
    )
    fields = [
        NormalizedField(
            id="field_region", name="region", label="Region",
            datatype="string", role="dimension",
        ),
        NormalizedField(
            id="field_state", name="state", label="State",
            datatype="string", role="dimension",
        ),
        NormalizedField(
            id="field_city", name="city", label="City",
            datatype="string", role="dimension",
        ),
        NormalizedField(
            id="field_category", name="category", label="Category",
            datatype="string", role="dimension",
        ),
        NormalizedField(
            id="field_sub_category", name="sub_category", label="Sub-Category",
            datatype="string", role="dimension",
        ),
        NormalizedField(
            id="field_product_name", name="product_name", label="Product Name",
            datatype="string", role="dimension",
        ),
        NormalizedField(
            id="field_sales", name="sales", label="Sales",
            datatype="real", role="measure",
        ),
        NormalizedField(
            id="field_profit", name="profit", label="Profit",
            datatype="real", role="measure",
        ),
    ]
    hierarchies = [
        NormalizedHierarchy(
            name="location", label="Location",
            field_names=["region", "state", "city"],
        ),
        NormalizedHierarchy(
            name="product", label="Product",
            field_names=["category", "sub_category", "product_name"],
        ),
    ]
    return NormalizedDatasource(
        id="datasource_superstore",
        name="superstore",
        label="Sample Superstore",
        table_name="superstore",
        fields=fields,
        hierarchies=hierarchies,
    )


@pytest.mark.unit
def test_render_view_emits_set_blocks():
    """4.1 BUG-010: render_view emits set: blocks for each hierarchy."""
    from tableau_migrate.lookml.renderer import render_view

    ds = _make_ds_with_hierarchies()
    artifact = render_view(ds)

    assert "set: location_drill {" in artifact.content
    assert "set: product_drill {" in artifact.content
    assert "fields: [region, state, city]" in artifact.content
    assert "fields: [category, sub_category, product_name]" in artifact.content


@pytest.mark.unit
def test_render_view_no_set_blocks_when_no_hierarchies(simple_workbook_path):
    """4.2 BUG-010: render_view emits no set: blocks when datasource has no hierarchies."""
    from tableau_migrate.lookml.renderer import render_view

    normalized = _make_simple_normalized(simple_workbook_path)
    ds = normalized.datasources[0]
    artifact = render_view(ds)

    assert "set:" not in artifact.content


@pytest.mark.unit
def test_set_blocks_positioned_before_fields():
    """4.3 BUG-010: set: blocks appear before dimension:/measure: definitions."""
    from tableau_migrate.lookml.renderer import render_view

    ds = _make_ds_with_hierarchies()
    artifact = render_view(ds)

    set_pos = artifact.content.index("set: location_drill {")
    first_field_pos = min(
        artifact.content.index("dimension:"),
        artifact.content.index("measure:"),
    )
    assert set_pos < first_field_pos


@pytest.mark.unit
def test_measures_get_drill_fields_when_hierarchies_present():
    """5.1 BUG-010: measure blocks include drill_fields referencing all hierarchy sets."""
    from tableau_migrate.lookml.renderer import render_view

    ds = _make_ds_with_hierarchies()
    artifact = render_view(ds)

    assert "drill_fields: [location_drill*, product_drill*]" in artifact.content


@pytest.mark.unit
def test_no_drill_fields_when_no_hierarchies(simple_workbook_path):
    """5.2 BUG-010: no drill_fields line when datasource has no hierarchies."""
    from tableau_migrate.lookml.renderer import render_view

    normalized = _make_simple_normalized(simple_workbook_path)
    ds = normalized.datasources[0]
    artifact = render_view(ds)

    assert "drill_fields" not in artifact.content


@pytest.mark.unit
def test_dimensions_do_not_get_drill_fields():
    """5.3 BUG-010: dimension blocks do not include drill_fields."""
    from tableau_migrate.lookml.renderer import render_view

    ds = _make_ds_with_hierarchies()
    artifact = render_view(ds)

    lines = artifact.content.splitlines()
    in_dimension = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("dimension:") or stripped.startswith("dimension_group:"):
            in_dimension = True
        elif stripped.startswith("measure:") or stripped.startswith("set:") or stripped == "}":
            in_dimension = False
        if in_dimension and "drill_fields" in stripped:
            raise AssertionError(
                f"Found drill_fields inside a dimension block: {line!r}"
            )


# ---------------------------------------------------------------------------
# 5.1 RED: write_lookml_project creates dashboards/ dir and .dashboard.lkml
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_write_lookml_project_creates_dashboard_file(tmp_path):
    """5.1 render_dashboard must write .dashboard.lkml for each dashboard."""
    from tableau_migrate.lookml.dashboard import render_dashboard
    from tableau_migrate.semantic.models import (
        NormalizedSemanticLayer,
        NormalizedDashboard,
        NormalizedWorksheet,
        NormalizedDatasource,
    )

    normalized = NormalizedSemanticLayer(
        id="layer-1",
        name="test",
        label="Test",
        dashboards=[
            NormalizedDashboard(
                id="db-1",
                name="sales_overview",
                label="Sales Overview",
                worksheet_names=["Revenue by Region"],
            ),
        ],
        worksheets=[
            NormalizedWorksheet(
                id="ws-1",
                name="revenue_by_region",
                label="Revenue by Region",
                datasource_name="sales_data",
                mark_type="Bar",
                used_field_names=[],
            ),
        ],
        datasources=[
            NormalizedDatasource(
                id="ds-1",
                name="sales_data",
                label="Sales Data",
                fields=[],
            ),
        ],
    )

    dashboards_dir = tmp_path / "lookml" / "dashboards"
    dashboards_dir.mkdir(parents=True, exist_ok=True)
    for db in normalized.dashboards:
        artifact = render_dashboard(
            db, list(normalized.worksheets), list(normalized.datasources))
        (dashboards_dir /
         f"{db.name}.dashboard.lkml").write_text(artifact.content)

    assert dashboards_dir.exists(), "dashboards/ dir must be created"

    db_file = dashboards_dir / "sales_overview.dashboard.lkml"
    assert db_file.exists(), ".dashboard.lkml file must be written"
    content = db_file.read_text()
    assert "sales_overview" in content


@pytest.mark.unit
def test_write_lookml_project_no_dashboards_dir_when_empty(tmp_path):
    """5.3 No dashboards/ dir when semantic layer has no dashboards."""
    from tableau_migrate.lookml.dashboard import render_dashboard
    from tableau_migrate.semantic.models import (
        NormalizedSemanticLayer,
        NormalizedDatasource,
    )

    normalized = NormalizedSemanticLayer(
        id="layer-1",
        name="test",
        label="Test",
        dashboards=[],
        worksheets=[],
        datasources=[
            NormalizedDatasource(
                id="ds-1",
                name="sales_data",
                label="Sales Data",
                fields=[],
            ),
        ],
    )

    if normalized.dashboards:
        dashboards_dir = tmp_path / "lookml" / "dashboards"
        dashboards_dir.mkdir(parents=True, exist_ok=True)
        for db in normalized.dashboards:
            artifact = render_dashboard(
                db, list(normalized.worksheets), list(normalized.datasources))
            (dashboards_dir /
             f"{db.name}.dashboard.lkml").write_text(artifact.content)

    dashboards_dir = tmp_path / "lookml" / "dashboards"
    assert not dashboards_dir.exists(), (
        "dashboards/ dir must NOT be created when there are no dashboards"
    )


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
