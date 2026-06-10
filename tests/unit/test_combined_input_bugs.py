"""RED → GREEN tests for bugs found in combined TWB+TDS run (11_combined).

Covers:
  - Bug 1: source_type absent from normalized_semantic_model output
  - Bug 2: Products drill-path hierarchy silently dropped
  - Bug 3: is_profitable rendered as measure type: string (invalid LookML)
  - Bug 4: days_to_ship uses bare ${order_date} instead of ${order_date_raw}
"""
import pytest


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _make_combined_ds():
    """Build a NormalizedDatasource that mirrors the 11_combined TDS content."""
    from tableau_migrate.semantic.models import NormalizedField, NormalizedHierarchy, NormalizedDatasource

    fields = [
        NormalizedField(id="f1", name="order_id", label="Order ID",
                        datatype="string", role="dimension"),
        NormalizedField(id="f2", name="region", label="Region",
                        datatype="string", role="dimension"),
        NormalizedField(id="f3", name="state", label="State",
                        datatype="string", role="dimension"),
        NormalizedField(id="f4", name="city", label="City",
                        datatype="string", role="dimension"),
        NormalizedField(id="f5", name="category", label="Category",
                        datatype="string", role="dimension"),
        NormalizedField(id="f6", name="sub_category",
                        label="Sub-Category", datatype="string", role="dimension"),
        NormalizedField(id="f7", name="product_name",
                        label="Product Name", datatype="string", role="dimension"),
        NormalizedField(id="f8", name="order_date",
                        label="Order Date", datatype="date", role="dimension"),
        NormalizedField(id="f9", name="ship_date",
                        label="Ship Date", datatype="date", role="dimension"),
        NormalizedField(id="f10", name="sales", label="Sales",
                        datatype="real", role="measure"),
        NormalizedField(id="f11", name="profit", label="Profit",
                        datatype="real", role="measure"),
        # Calculated: days_to_ship — references date dimension_groups
        NormalizedField(
            id="f12", name="days_to_ship", label="Days to Ship",
            datatype="real", role="measure",
            formula="DATEDIFF('day', [Order Date], [Ship Date])",
        ),
        # Calculated: is_profitable — string result over aggregate
        NormalizedField(
            id="f13", name="is_profitable", label="Is Profitable",
            datatype="string", role="dimension",
            formula='IF SUM([Profit]) > 0 THEN "Yes" ELSE "No" END',
        ),
    ]
    hierarchies = [
        NormalizedHierarchy(name="geography", label="Geography",
                            field_names=["region", "state", "city"]),
        NormalizedHierarchy(name="products", label="Products",
                            field_names=["category", "sub_category", "product_name"]),
    ]
    return NormalizedDatasource(
        id="ds1", name="sales_analytics", label="Sales Analytics",
        connection_class="textscan",
        fields=fields,
        hierarchies=hierarchies,
    )


# ---------------------------------------------------------------------------
# Bug 1: source_type in NormalizedSemanticLayer
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_normalize_inventory_combined_source_type():
    """Bug 1: normalize_inventory with source_type='combined' must set that value."""
    from tableau_migrate.inventory.models import WorkbookInventory, DatasourceInventory
    from tableau_migrate.semantic.normalize import normalize_inventory

    inv = WorkbookInventory(
        workbook_name="test_wb",
        datasources=[
            DatasourceInventory(
                name="sales_analytics",
                caption="Sales Analytics",
                connection_class="textscan",
            )
        ],
    )
    normalized = normalize_inventory(inv, source_type="combined")
    assert normalized.source_type == "combined"


@pytest.mark.unit
def test_normalized_model_json_contains_source_type():
    """Bug 1: model_dump_json() output must include source_type='combined'."""
    from tableau_migrate.inventory.models import WorkbookInventory, DatasourceInventory
    from tableau_migrate.semantic.normalize import normalize_inventory

    inv = WorkbookInventory(
        workbook_name="test_wb",
        datasources=[
            DatasourceInventory(
                name="sales_analytics",
                caption="Sales Analytics",
                connection_class="textscan",
            )
        ],
    )
    normalized = normalize_inventory(inv, source_type="combined")
    json_str = normalized.model_dump_json()
    assert '"source_type"' in json_str
    assert '"combined"' in json_str


# ---------------------------------------------------------------------------
# Bug 2: Products drill-path must appear as a set: block in rendered LookML
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_both_drill_path_hierarchies_rendered():
    """Bug 2: both Geography and Products hierarchies must produce set: blocks."""
    from tableau_migrate.lookml.renderer import render_view

    ds = _make_combined_ds()
    artifact = render_view(ds)

    assert "set: geography_drill" in artifact.content
    assert "set: products_drill" in artifact.content


@pytest.mark.unit
def test_products_set_contains_correct_fields():
    """Bug 2: products_drill set must list category, sub_category, product_name."""
    from tableau_migrate.lookml.renderer import render_view

    ds = _make_combined_ds()
    artifact = render_view(ds)

    # Find the products_drill set block
    assert "category, sub_category, product_name" in artifact.content or (
        "category" in artifact.content
        and "sub_category" in artifact.content
        and "product_name" in artifact.content
    )


# ---------------------------------------------------------------------------
# Bug 3: is_profitable must NOT be rendered as measure type: string
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_is_profitable_not_measure_type_string():
    """Bug 3: 'is_profitable' must not emit 'measure: ... type: string'."""
    from tableau_migrate.lookml.renderer import render_view

    ds = _make_combined_ds()
    artifact = render_view(ds)

    # Collect the is_profitable block
    lines = artifact.content.splitlines()
    in_block = False
    block_lines = []
    for line in lines:
        if "is_profitable" in line and "{" in line:
            in_block = True
        if in_block:
            block_lines.append(line)
            if line.strip() == "}":
                break

    block_text = "\n".join(block_lines)
    # Must not be "measure: is_profitable { ... type: string"
    assert not ("measure:" in block_text and "type: string" in block_text), (
        f"is_profitable rendered as measure with type: string:\n{block_text}"
    )


@pytest.mark.unit
def test_is_profitable_rendered_as_dimension_or_yesno():
    """Bug 3: is_profitable (string CASE over aggregate) → dimension, not measure."""
    from tableau_migrate.lookml.renderer import render_view

    ds = _make_combined_ds()
    artifact = render_view(ds)

    # Must appear as a dimension block
    assert "dimension: is_profitable" in artifact.content, (
        f"Expected 'dimension: is_profitable' in:\n{artifact.content}"
    )


# ---------------------------------------------------------------------------
# Bug 4: days_to_ship must reference ${order_date_raw} and ${ship_date_raw}
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# _inject_missing_fields: fields dropped by LLM are re-added
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_inject_missing_fields_adds_dropped_dimension():
    """_inject_missing_fields should add a dimension the LLM omitted."""
    from tableau_migrate.agent.phases import _inject_missing_fields

    content = """view: test {
  sql_table_name: test ;;

  dimension: order_id {
    type: string
    sql: ${TABLE}.order_id ;;
  }
}"""
    fields = [
        {"name": "order_id", "lookml_type": "dimension",
         "sql": "${TABLE}.order_id", "datatype": "string"},
        {"name": "is_profitable", "lookml_type": "dimension",
         "sql": "CASE WHEN SUM(${profit}) > 0 THEN 'Yes' ELSE 'No' END",
         "datatype": "string", "label": "Is Profitable",
         "description": "Whether profitable"},
    ]
    result = _inject_missing_fields(content, fields)
    assert "dimension: is_profitable" in result
    assert "CASE WHEN SUM" in result
    assert "Whether profitable" in result


@pytest.mark.unit
def test_inject_missing_fields_skips_present():
    """_inject_missing_fields should not duplicate existing fields."""
    from tableau_migrate.agent.phases import _inject_missing_fields

    content = """view: test {
  dimension: order_id {
    type: string
    sql: ${TABLE}.order_id ;;
  }
}"""
    fields = [
        {"name": "order_id", "lookml_type": "dimension",
         "sql": "${TABLE}.order_id", "datatype": "string"},
    ]
    result = _inject_missing_fields(content, fields)
    assert result == content


# ---------------------------------------------------------------------------
# Bug 4: DATEDIFF raw suffix
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_datediff_translation_uses_raw_timeframe():
    """Bug 4: DATEDIFF on date fields must use _raw suffix in LookML SQL."""
    from tableau_migrate.calculations.translator import translate_formula

    result = translate_formula("DATEDIFF('day', [Order Date], [Ship Date])")
    assert result.status == "supported"
    assert result.sql_candidate is not None
    sql = result.sql_candidate
    # Should reference raw timeframes, not bare dimension_group names
    assert "order_date_raw" in sql or "${order_date_raw}" in sql, (
        f"Expected order_date_raw in SQL, got: {sql}"
    )
    assert "ship_date_raw" in sql or "${ship_date_raw}" in sql, (
        f"Expected ship_date_raw in SQL, got: {sql}"
    )


@pytest.mark.unit
def test_days_to_ship_lookml_uses_raw_suffix():
    """Bug 4: days_to_ship rendered LookML must use ${order_date_raw} not ${order_date}."""
    from tableau_migrate.lookml.renderer import render_view

    ds = _make_combined_ds()
    artifact = render_view(ds)

    lines = artifact.content.splitlines()
    in_block = False
    block_lines = []
    for line in lines:
        if "days_to_ship" in line and "{" in line:
            in_block = True
        if in_block:
            block_lines.append(line)
            if line.strip() == "}":
                break

    block_text = "\n".join(block_lines)
    assert "order_date_raw" in block_text, (
        f"Expected order_date_raw in days_to_ship block:\n{block_text}"
    )
    assert "ship_date_raw" in block_text, (
        f"Expected ship_date_raw in days_to_ship block:\n{block_text}"
    )
