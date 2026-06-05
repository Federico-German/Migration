"""RED tests for workbook inventory extraction (tasks 4.1-4.7)."""

import pytest


# ---------------------------------------------------------------------------
# Workbook name derivation (tasks 1.1–1.3)
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_workbook_name_derived_from_filename_when_no_caption():
    """1.1 workbook_name uses filename stem when <workbook> has no caption."""
    from tableau_migrate.tableau_parser.parser import parse_xml
    from tableau_migrate.inventory.extractor import extract_inventory

    xml = b"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2023.1.0' version='21.2'>
  <datasources />
</workbook>"""
    doc = parse_xml(xml, source_path="complex_superstore.twb")
    inv = extract_inventory(doc)

    assert inv.workbook_name == "complex_superstore"


@pytest.mark.unit
def test_workbook_name_derived_from_caption_when_present():
    """1.2 workbook_name uses caption attribute when present."""
    from tableau_migrate.tableau_parser.parser import parse_xml
    from tableau_migrate.inventory.extractor import extract_inventory

    xml = b"""<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='My Custom Name' source-build='2023.1.0' version='21.2'>
  <datasources />
</workbook>"""
    doc = parse_xml(xml, source_path="some_file.twb")
    inv = extract_inventory(doc)

    assert inv.workbook_name == "My Custom Name"


@pytest.mark.unit
def test_workbook_name_never_uses_source_build():
    """1.3 workbook_name is never the source-build version string."""
    from tableau_migrate.tableau_parser.parser import parse_xml
    from tableau_migrate.inventory.extractor import extract_inventory

    xml = b"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2023.1.0' version='21.2'>
  <datasources />
</workbook>"""
    doc = parse_xml(xml, source_path="sales_report.twb")
    inv = extract_inventory(doc)

    assert inv.workbook_name == "sales_report"
    assert inv.workbook_name != "2023.1.0"


# ---------------------------------------------------------------------------
# 4.1  Dashboards, worksheets, and data sources appear in the inventory
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_inventory_contains_dashboards(simple_workbook_path):
    """4.1a Dashboards from simple_workbook.twb appear in the inventory."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = load_workbook(simple_workbook_path)
    inv = extract_inventory(doc)

    assert len(inv.dashboards) == 1
    assert inv.dashboards[0].name == "Executive Overview"


@pytest.mark.unit
def test_inventory_contains_worksheets(simple_workbook_path):
    """4.1b Worksheets from simple_workbook.twb appear in the inventory."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = load_workbook(simple_workbook_path)
    inv = extract_inventory(doc)

    worksheet_names = [ws.name for ws in inv.worksheets]
    assert "Sales by Category" in worksheet_names
    assert "Profit Overview" in worksheet_names


@pytest.mark.unit
def test_inventory_contains_datasources(simple_workbook_path):
    """4.1c Data sources from simple_workbook.twb appear in the inventory."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = load_workbook(simple_workbook_path)
    inv = extract_inventory(doc)

    assert len(inv.datasources) >= 1
    ds_names = [ds.name for ds in inv.datasources]
    assert "superstore" in ds_names


# ---------------------------------------------------------------------------
# 4.2  Calculated field formulas and dependencies are extracted
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_calculated_fields_have_formula(workbook_with_calculations_path):
    """4.2a Calculated fields include their formula text."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = load_workbook(workbook_with_calculations_path)
    inv = extract_inventory(doc)

    all_calcs = [
        f for ds in inv.datasources for f in ds.calculated_fields
    ]
    assert len(all_calcs) >= 1
    formulas = [c.formula for c in all_calcs]
    assert any("SUM([Profit])" in f for f in formulas)


@pytest.mark.unit
def test_calculated_fields_have_dependencies(workbook_with_calculations_path):
    """4.2b Calculated fields record referenced source fields."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = load_workbook(workbook_with_calculations_path)
    inv = extract_inventory(doc)

    all_calcs = [
        f for ds in inv.datasources for f in ds.calculated_fields
    ]
    # At least one calculated field should have referenced fields recorded
    assert any(len(c.referenced_fields) > 0 for c in all_calcs)


# ---------------------------------------------------------------------------
# 4.3  Field-to-worksheet and worksheet-to-dashboard usage edges
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_field_to_worksheet_usage_edges(simple_workbook_path):
    """4.3a Fields used in a worksheet are recorded in the inventory."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = load_workbook(simple_workbook_path)
    inv = extract_inventory(doc)

    ws = next(w for w in inv.worksheets if w.name == "Sales by Category")
    assert len(ws.used_fields) >= 1
    field_names = [f.name for f in ws.used_fields]
    assert "[Category]" in field_names or "[Sales]" in field_names


@pytest.mark.unit
def test_worksheet_to_dashboard_usage_edges(simple_workbook_path):
    """4.3b Worksheets contained in a dashboard are recorded in the inventory."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = load_workbook(simple_workbook_path)
    inv = extract_inventory(doc)

    dashboard = inv.dashboards[0]
    contained_names = [w.name for w in dashboard.worksheets]
    assert "Sales by Category" in contained_names
    assert "Profit Overview" in contained_names


@pytest.mark.unit
def test_salesforce_dashboard_contains_all_worksheets(fixtures_dir):
    """4.3c Salesforce fixture (modern zone format) — Open Pipeline dashboard lists all 7 worksheets."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory

    path = fixtures_dir / "salesforce_open_pipeline.twbx"
    doc = load_workbook(path)
    inv = extract_inventory(doc)

    dashboard_names = [d.name for d in inv.dashboards]
    assert "Open Pipeline" in dashboard_names, f"Expected 'Open Pipeline' dashboard, got: {dashboard_names}"

    open_pipeline = next(
        d for d in inv.dashboards if d.name == "Open Pipeline")
    contained_names = [w.name for w in open_pipeline.worksheets]

    expected = [
        "Avg Days per Opportunity",
        "Breakdown by Stage",
        "Manager",
        "Open Opportunities by Stage",
        "Top 10 Opportunities",
        "Total Expected Amount",
        "Total Opportunities Closing",
    ]
    for ws_name in expected:
        assert ws_name in contained_names, (
            f"Expected worksheet {ws_name!r} in 'Open Pipeline' dashboard, "
            f"but only found: {contained_names}"
        )


@pytest.mark.unit
def test_type_v2_filter_zones_excluded_from_dashboard_worksheets():
    """4.3d Zones with type-v2 attribute (filters, text, titles) are NOT counted as worksheet refs."""
    from tableau_migrate.tableau_parser.parser import parse_xml
    from tableau_migrate.inventory.extractor import extract_inventory

    xml = b"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2023.1.0' version='21.2'>
  <worksheets>
    <worksheet name='Breakdown by Stage' />
    <worksheet name='Top 10 Opportunities' />
  </worksheets>
  <dashboards>
    <dashboard name='Test Dashboard'>
      <zones>
        <zone name='Breakdown by Stage' />
        <zone name='Breakdown by Stage' type-v2='filter' param='some-param' />
        <zone type-v2='text' />
        <zone type-v2='title' />
        <zone name='Top 10 Opportunities' />
      </zones>
    </dashboard>
  </dashboards>
</workbook>"""
    doc = parse_xml(xml, source_path="test.twb")
    inv = extract_inventory(doc)

    assert len(inv.dashboards) == 1
    dashboard = inv.dashboards[0]
    contained_names = [w.name for w in dashboard.worksheets]

    assert "Breakdown by Stage" in contained_names, "Worksheet zone (no type-v2) must be included"
    assert "Top 10 Opportunities" in contained_names, "Worksheet zone (no type-v2) must be included"
    assert contained_names.count("Breakdown by Stage") == 1, (
        "Filter zone with same name as worksheet must NOT create a duplicate"
    )
    assert len(contained_names) == 2, (
        f"Only 2 unique worksheet zones expected, got {len(contained_names)}: {contained_names}"
    )


# ---------------------------------------------------------------------------
# 4.4  Missing optional metadata produces structured warnings without failing
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_missing_optional_metadata_produces_warnings(tmp_path):
    """4.4 Missing optional metadata records warnings but does not fail."""
    from tableau_migrate.tableau_parser.parser import parse_xml
    from tableau_migrate.inventory.extractor import extract_inventory

    # Minimal workbook with no dashboards or worksheets — just a datasource
    minimal_xml = b"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2023.1.0' version='21.2'>
  <datasources>
    <datasource name='minimal_ds' inline='true'>
      <connection class='textscan' dbname='/data/x.csv' />
    </datasource>
  </datasources>
</workbook>"""
    doc = parse_xml(minimal_xml, source_path="minimal.twb")
    inv = extract_inventory(doc)

    # Should succeed; warnings are acceptable
    assert inv is not None
    assert isinstance(inv.warnings, list)


# ---------------------------------------------------------------------------
# 4.5  Inventory extraction is deterministic across two runs
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_inventory_extraction_is_deterministic(simple_workbook_path):
    """4.5 Extracting inventory twice on the same document produces equal results."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = load_workbook(simple_workbook_path)
    inv1 = extract_inventory(doc)
    inv2 = extract_inventory(doc)

    assert inv1 == inv2


# ---------------------------------------------------------------------------
# 4.6  Inventory extraction never invokes the OpenAI mock
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_inventory_extraction_never_calls_openai(
    simple_workbook_path, openai_mock_that_fails, monkeypatch
):
    """4.6 Inventory extraction must not invoke the OpenAI provider."""
    import tableau_migrate.inventory.extractor as extractor_module
    monkeypatch.setattr(
        extractor_module, "_llm_provider", openai_mock_that_fails, raising=False
    )

    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = load_workbook(simple_workbook_path)
    inv = extract_inventory(doc)
    assert inv is not None


# ---------------------------------------------------------------------------
# 4.7  Integration test: end-to-end ingestion + inventory via .twbx
# ---------------------------------------------------------------------------

@pytest.mark.integration
def test_end_to_end_ingestion_and_inventory_from_twbx(simple_packaged_workbook_path):
    """4.7 Integration: loading a .twbx and extracting inventory succeeds."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = load_workbook(simple_packaged_workbook_path)
    inv = extract_inventory(doc)

    assert inv is not None
    assert len(inv.datasources) >= 1


# ---------------------------------------------------------------------------
# BUG-007  referenced_fields deduplication (tasks 1.1–2.2)
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_extract_field_references_deduplicates_repeated_fields():
    """1.1 A field referenced multiple times appears only once in the result."""
    from tableau_migrate.inventory.extractor import _extract_field_references

    formula = "IF [Profit] > 0 THEN 1 ELSEIF [Profit] = 0 THEN 0 END"
    assert _extract_field_references(formula) == ["[Profit]"]


@pytest.mark.unit
def test_extract_field_references_preserves_order_of_first_occurrence():
    """1.2 First-occurrence order is preserved; duplicates are dropped."""
    from tableau_migrate.inventory.extractor import _extract_field_references

    assert _extract_field_references("[A] + [B] + [A]") == ["[A]", "[B]"]


@pytest.mark.unit
def test_extract_field_references_no_fields():
    """1.3 A formula with no bracket references returns an empty list."""
    from tableau_migrate.inventory.extractor import _extract_field_references

    assert _extract_field_references("1 + 2") == []


@pytest.mark.unit
def test_profit_status_referenced_fields_deduplicated():
    """2.1 BUG-007: profit_status formula produces exactly one [Profit] entry."""
    from tableau_migrate.inventory.extractor import _extract_field_references

    formula = "IF [Profit] > 0 THEN 'Profitable' ELSEIF [Profit] = 0 THEN 'Break Even' ELSE 'Loss' END"
    result = _extract_field_references(formula)
    assert result == ["[Profit]"]


@pytest.mark.unit
def test_order_value_tier_referenced_fields_deduplicated():
    """2.2 BUG-007: order_value_tier formula produces exactly one [Sales] entry."""
    from tableau_migrate.inventory.extractor import _extract_field_references

    formula = "IF [Sales] >= 1000 THEN 'High' ELSEIF [Sales] >= 300 THEN 'Medium' ELSE 'Low' END"
    result = _extract_field_references(formula)
    assert result == ["[Sales]"]


# ---------------------------------------------------------------------------
# BUG-010  drill-path extraction (tasks 2.1–2.3)
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_drill_paths_extracted_from_datasource(workbook_with_drill_paths_path):
    """2.1 BUG-010: drill-paths are extracted from datasource into DrillPathInventory."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = load_workbook(workbook_with_drill_paths_path)
    inv = extract_inventory(doc)

    ds = next(d for d in inv.datasources if d.name == "superstore")
    assert len(ds.drill_paths) == 2

    names = [dp.name for dp in ds.drill_paths]
    assert "Location" in names
    assert "Product" in names

    location = next(dp for dp in ds.drill_paths if dp.name == "Location")
    assert location.fields == ["[Region]", "[State]", "[City]"]

    product = next(dp for dp in ds.drill_paths if dp.name == "Product")
    assert product.fields == ["[Category]", "[Sub-Category]", "[Product Name]"]


@pytest.mark.unit
def test_drill_path_fields_preserve_order(workbook_with_drill_paths_path):
    """2.2 BUG-010: field order within each drill-path matches the XML order."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = load_workbook(workbook_with_drill_paths_path)
    inv = extract_inventory(doc)

    ds = next(d for d in inv.datasources if d.name == "superstore")
    location = next(dp for dp in ds.drill_paths if dp.name == "Location")

    assert location.fields[0] == "[Region]"
    assert location.fields[1] == "[State]"
    assert location.fields[2] == "[City]"


@pytest.mark.unit
def test_datasource_without_drill_paths_has_empty_list(simple_workbook_path):
    """2.3 BUG-010: datasource with no <drill-paths> element yields drill_paths == []."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = load_workbook(simple_workbook_path)
    inv = extract_inventory(doc)

    ds = next(d for d in inv.datasources if d.name == "superstore")
    assert ds.drill_paths == []
