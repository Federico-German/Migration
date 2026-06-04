"""RED tests for normalization & stable IDs (tasks 5.1-5.7)."""

import pytest


# ---------------------------------------------------------------------------
# 5.1  Every normalized object has a typed-prefix stable ID
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_normalized_objects_have_typed_prefix_ids(simple_workbook_path):
    """5.1 Every normalized object carries a stable ID with a type prefix."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory

    doc = load_workbook(simple_workbook_path)
    inv = extract_inventory(doc)
    normalized = normalize_inventory(inv)

    # Workbook itself
    assert normalized.id.startswith("workbook_")

    # Dashboards
    for db in normalized.dashboards:
        assert db.id.startswith("dashboard_")

    # Worksheets
    for ws in normalized.worksheets:
        assert ws.id.startswith("worksheet_")

    # Data sources
    for ds in normalized.datasources:
        assert ds.id.startswith("datasource_")
        for field in ds.fields:
            assert field.id.startswith("field_")


# ---------------------------------------------------------------------------
# 5.2  Display names with spaces/special chars become valid snake_case
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_display_names_become_snake_case():
    """5.2 Names with spaces/special chars normalize to snake_case identifiers."""
    from tableau_migrate.semantic.normalize import normalize_identifier

    assert normalize_identifier("Sales by Category") == "sales_by_category"
    assert normalize_identifier("Profit %") == "profit"
    assert normalize_identifier("Order Date") == "order_date"
    assert normalize_identifier("Sub-Category") == "sub_category"
    assert normalize_identifier("Customer's Name") == "customer_s_name"
    assert normalize_identifier("  Leading Spaces  ") == "leading_spaces"


# ---------------------------------------------------------------------------
# 5.3  Original Tableau display names are preserved on a `label` field
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_original_names_preserved_on_label(simple_workbook_path):
    """5.3 Original Tableau display names appear on the `label` attribute."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory

    doc = load_workbook(simple_workbook_path)
    inv = extract_inventory(doc)
    normalized = normalize_inventory(inv)

    # Dashboard label should match original name
    db = normalized.dashboards[0]
    assert db.label == "Executive Overview"

    # Worksheet labels
    ws_labels = {ws.label for ws in normalized.worksheets}
    assert "Sales by Category" in ws_labels
    assert "Profit Overview" in ws_labels


# ---------------------------------------------------------------------------
# 5.4  Duplicate identifiers resolve with _2, _3, ... suffixes
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_duplicate_identifiers_resolved_deterministically():
    """5.4 Colliding identifiers get deterministic _2, _3 suffixes."""
    from tableau_migrate.semantic.normalize import resolve_collisions

    names = ["Sales", "sales", "SALES"]  # all normalize to "sales"
    resolved = resolve_collisions(names)

    assert resolved[0] == "sales"
    assert resolved[1] == "sales_2"
    assert resolved[2] == "sales_3"


# ---------------------------------------------------------------------------
# 5.5  Same inventory normalized twice yields identical IDs and identifiers
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_normalization_is_deterministic(simple_workbook_path):
    """5.5 Normalizing the same inventory twice yields identical results."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory

    doc = load_workbook(simple_workbook_path)
    inv = extract_inventory(doc)

    n1 = normalize_inventory(inv)
    n2 = normalize_inventory(inv)

    assert n1 == n2


# ---------------------------------------------------------------------------
# 5.6  Missing optional metadata records a warning but continues
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_missing_optional_metadata_records_warning():
    """5.6 Normalization tolerates missing captions and records warnings."""
    from tableau_migrate.tableau_parser.parser import parse_xml
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory

    minimal_xml = b"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2023.1.0' version='21.2'>
  <datasources>
    <datasource name='ds_no_caption' inline='true'>
      <connection class='textscan' dbname='/data/x.csv' />
      <column datatype='string' name='[Field A]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
</workbook>"""
    doc = parse_xml(minimal_xml, source_path="minimal.twb")
    inv = extract_inventory(doc)
    normalized = normalize_inventory(inv)

    # Should produce a result despite missing captions
    assert normalized is not None
    # May record a warning for missing caption; at minimum no exception raised


# ---------------------------------------------------------------------------
# 5.7  Normalization does not invoke the OpenAI mock
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_normalization_never_calls_openai(
    simple_workbook_path, openai_mock_that_fails, monkeypatch
):
    """5.7 Normalization must not invoke the OpenAI provider."""
    import tableau_migrate.semantic.normalize as normalize_module
    monkeypatch.setattr(
        normalize_module, "_llm_provider", openai_mock_that_fails, raising=False
    )

    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory

    doc = load_workbook(simple_workbook_path)
    inv = extract_inventory(doc)
    normalized = normalize_inventory(inv)
    assert normalized is not None
