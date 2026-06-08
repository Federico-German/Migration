"""Tests for LOD field classification (tasks 2.1, 8.1)."""
import pytest


def _make_field(
    name="field",
    datatype="real",
    role="measure",
    formula=None,
):
    from tableau_migrate.semantic.models import NormalizedField
    return NormalizedField(
        id=f"field_{name}",
        name=name,
        label=name.replace("_", " ").title(),
        datatype=datatype,
        role=role,
        formula=formula,
    )


# ---------------------------------------------------------------------------
# Task 2.1: LOD category classification
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_simple_fixed_lod_classified_as_lod_expression():
    """Simple FIXED LOD → lod_expression."""
    from tableau_migrate.classification.rules import classify_field

    field = _make_field(
        name="customer_total_sales",
        formula="{FIXED [Customer ID] : SUM([Sales])}",
    )
    result = classify_field(field)
    assert result.category == "lod_expression"


@pytest.mark.unit
def test_include_lod_classified_as_lod_expression():
    """INCLUDE LOD → lod_expression."""
    from tableau_migrate.classification.rules import classify_field

    field = _make_field(
        name="order_total_sales",
        formula="{INCLUDE [Order ID] : SUM([Sales])}",
    )
    result = classify_field(field)
    assert result.category == "lod_expression"


@pytest.mark.unit
def test_exclude_lod_classified_as_lod_expression():
    """EXCLUDE LOD → lod_expression."""
    from tableau_migrate.classification.rules import classify_field

    field = _make_field(
        name="category_avg_discount",
        formula="{EXCLUDE [Category] : AVG([Discount])}",
    )
    result = classify_field(field)
    assert result.category == "lod_expression"


@pytest.mark.unit
def test_nested_lod_classified_as_unsupported():
    """Nested LOD → unsupported (unchanged)."""
    from tableau_migrate.classification.rules import classify_field

    field = _make_field(
        name="nested_lod",
        formula="{FIXED [Category] : AVG({FIXED [Product] : SUM([Sales])})}",
    )
    result = classify_field(field)
    assert result.category == "unsupported"


@pytest.mark.unit
def test_embedded_lod_in_larger_formula_classified_as_lod_expression():
    """LOD embedded in a larger formula → lod_expression."""
    from tableau_migrate.classification.rules import classify_field

    field = _make_field(
        name="sales_ratio_to_region",
        formula="SUM([Sales]) / {FIXED [Region] : SUM([Sales])}",
    )
    result = classify_field(field)
    assert result.category == "lod_expression"


@pytest.mark.unit
def test_non_lod_formula_unchanged():
    """Non-LOD formula → not lod_expression (calculated_measure or calculated_dimension)."""
    from tableau_migrate.classification.rules import classify_field

    field = _make_field(
        name="profit_ratio",
        formula="SUM([Profit]) / SUM([Sales])",
        role="measure",
    )
    result = classify_field(field)
    assert result.category != "lod_expression"


@pytest.mark.unit
def test_lod_expression_has_zero_confidence():
    """lod_expression classification → confidence=0.0."""
    from tableau_migrate.classification.rules import classify_field

    field = _make_field(
        name="customer_sales",
        formula="{FIXED [Customer ID] : SUM([Sales])}",
    )
    result = classify_field(field)
    assert result.category == "lod_expression"
    assert result.confidence == 0.0


@pytest.mark.unit
def test_lod_expression_has_human_review_recommended():
    """lod_expression classification → human_review_recommended=True."""
    from tableau_migrate.classification.rules import classify_field

    field = _make_field(
        name="customer_sales",
        formula="{FIXED [Customer ID] : SUM([Sales])}",
    )
    result = classify_field(field)
    assert result.category == "lod_expression"
    assert result.human_review_recommended is True


# ---------------------------------------------------------------------------
# Task 8.1: Integration — end-to-end classification of all LOD types from fixture
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_fixture_lod_types_classify_correctly():
    """End-to-end: parse workbook_with_lod.twb and verify LOD field categories."""
    from pathlib import Path
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory
    from tableau_migrate.classification.rules import classify_field

    fixture = Path(__file__).parent.parent / \
        "fixtures" / "workbook_with_lod.twb"
    doc = load_workbook(fixture)
    inventory = extract_inventory(doc)
    normalized = normalize_inventory(inventory)

    ds = normalized.datasources[0]
    field_map = {f.name: classify_field(f) for f in ds.fields if f.formula}

    lod_expression_fields = {
        "customer_total_sales",
        "order_total_sales",
        "category_avg_discount",
        "sales_ratio_to_region",
    }
    for name in lod_expression_fields:
        assert name in field_map, f"Field {name!r} not found in parsed fixture"
        assert field_map[name].category == "lod_expression", (
            f"{name}: expected lod_expression, got {field_map[name].category}"
        )

    assert "nested_lod" in field_map
    assert field_map["nested_lod"].category == "unsupported"
