"""RED tests for federated datasource field backfill.

Bug: When a datasource (e.g. federated) doesn't declare all its fields as
<column> elements in the TWB XML, the extractor only captures what's in
<column> nodes.  However, worksheets reference additional fields via
<datasource-dependencies> that are used but missing from the datasource
field list.

Fix: After extracting datasources and worksheets, reconcile worksheet
used_fields back into the datasource's field list so that no silently
dropped fields occur.
"""

import pytest


# ---------------------------------------------------------------------------
# Helper: build a minimal TWB XML with a federated datasource that has
# fewer <column> elements than the worksheets actually use.
# ---------------------------------------------------------------------------

_FEDERATED_TWB_XML = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='Amazon Sales' version='21.2'>
  <datasources>
    <datasource name='federated.0fe1kgi0xnq78p17wifi41j35mvm' caption='Amazon Sales data'>
      <connection class='federated' />
      <column name='[Country]' datatype='string' role='dimension' />
      <column name='[Item Type]' datatype='string' role='dimension' />
      <column name='[Order ID]' datatype='integer' role='dimension' />
      <column name='[Sales Channel]' datatype='string' role='dimension' />
      <column name='[Total Profit]' datatype='real' role='measure' />
      <column name='[Total Revenue]' datatype='real' role='measure' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='KPIs'>
      <table>
        <view>
          <datasource-dependencies datasource='federated.0fe1kgi0xnq78p17wifi41j35mvm'>
            <column name='[Item Type]' datatype='string' role='dimension' />
            <column name='[Region]' datatype='string' role='dimension' />
            <column name='[Ship Date]' datatype='date' role='dimension' />
            <column name='[Total Profit]' datatype='real' role='measure' />
            <column name='[Total Revenue]' datatype='real' role='measure' />
            <column name='[Units Sold]' datatype='integer' role='measure' />
          </datasource-dependencies>
        </view>
      </table>
    </worksheet>
  </worksheets>
  <dashboards>
    <dashboard name='Amazon Sales'>
      <zones>
        <zone name='KPIs' />
      </zones>
    </dashboard>
  </dashboards>
</workbook>"""


@pytest.mark.unit
def test_federated_datasource_backfills_missing_fields():
    """Fields referenced in worksheets but absent from datasource <column>
    elements must be backfilled into the datasource's field list."""
    from tableau_migrate.tableau_parser.parser import parse_xml
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = parse_xml(_FEDERATED_TWB_XML, source_path="amazon.twb")
    inv = extract_inventory(doc)

    ds = inv.datasources[0]
    field_names = {f.name for f in ds.fields}

    # These 6 were already declared as <column> elements
    assert "[Country]" in field_names
    assert "[Item Type]" in field_names
    assert "[Order ID]" in field_names
    assert "[Sales Channel]" in field_names
    assert "[Total Profit]" in field_names
    assert "[Total Revenue]" in field_names

    # These 3 were MISSING from <column> but used in the worksheet
    assert "[Region]" in field_names, "Region should be backfilled from worksheet usage"
    assert "[Ship Date]" in field_names, "Ship Date should be backfilled from worksheet usage"
    assert "[Units Sold]" in field_names, "Units Sold should be backfilled from worksheet usage"


@pytest.mark.unit
def test_backfilled_fields_preserve_datatype_and_role():
    """Backfilled fields must carry the correct datatype and role from the
    worksheet's datasource-dependencies metadata."""
    from tableau_migrate.tableau_parser.parser import parse_xml
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = parse_xml(_FEDERATED_TWB_XML, source_path="amazon.twb")
    inv = extract_inventory(doc)

    ds = inv.datasources[0]
    fields_by_name = {f.name: f for f in ds.fields}

    region = fields_by_name["[Region]"]
    assert region.datatype == "string"
    assert region.role == "dimension"

    ship_date = fields_by_name["[Ship Date]"]
    assert ship_date.datatype == "date"
    assert ship_date.role == "dimension"

    units_sold = fields_by_name["[Units Sold]"]
    assert units_sold.datatype == "integer"
    assert units_sold.role == "measure"


@pytest.mark.unit
def test_backfill_does_not_duplicate_existing_fields():
    """Fields already present in the datasource must NOT be duplicated
    when the same field appears in worksheet used_fields."""
    from tableau_migrate.tableau_parser.parser import parse_xml
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = parse_xml(_FEDERATED_TWB_XML, source_path="amazon.twb")
    inv = extract_inventory(doc)

    ds = inv.datasources[0]
    all_names = [f.name for f in ds.fields]

    # Total Profit exists in both <column> and <datasource-dependencies>;
    # must appear exactly once.
    assert all_names.count("[Total Profit]") == 1
    assert all_names.count("[Item Type]") == 1


@pytest.mark.unit
def test_backfill_emits_warning_for_added_fields():
    """A warning should be emitted for each field backfilled from worksheet
    usage so the user knows the datasource schema was incomplete."""
    from tableau_migrate.tableau_parser.parser import parse_xml
    from tableau_migrate.inventory.extractor import extract_inventory

    doc = parse_xml(_FEDERATED_TWB_XML, source_path="amazon.twb")
    inv = extract_inventory(doc)

    backfill_warnings = [
        w for w in inv.warnings
        if "backfill" in w.lower() or "worksheet usage" in w.lower()
    ]
    assert len(backfill_warnings) >= 1, (
        "Expected at least one warning about backfilled fields"
    )


@pytest.mark.unit
def test_backfill_no_op_when_all_fields_declared():
    """When datasource <column> elements already cover all worksheet
    fields, no backfill should occur and no extra warnings emitted."""
    from tableau_migrate.tableau_parser.parser import parse_xml
    from tableau_migrate.inventory.extractor import extract_inventory

    xml = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='Complete' version='21.2'>
  <datasources>
    <datasource name='ds1' caption='Complete DS'>
      <connection class='textscan' />
      <column name='[Sales]' datatype='real' role='measure' />
      <column name='[Region]' datatype='string' role='dimension' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet1'>
      <table>
        <view>
          <datasource-dependencies datasource='ds1'>
            <column name='[Sales]' datatype='real' role='measure' />
            <column name='[Region]' datatype='string' role='dimension' />
          </datasource-dependencies>
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>"""

    doc = parse_xml(xml, source_path="complete.twb")
    inv = extract_inventory(doc)

    ds = inv.datasources[0]
    assert len(ds.fields) == 2
    backfill_warnings = [
        w for w in inv.warnings
        if "backfill" in w.lower() or "worksheet usage" in w.lower()
    ]
    assert len(backfill_warnings) == 0


@pytest.mark.unit
def test_backfilled_fields_flow_through_normalization():
    """Backfilled fields must appear in the normalized model and be
    available for downstream LookML generation."""
    from tableau_migrate.tableau_parser.parser import parse_xml
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory

    doc = parse_xml(_FEDERATED_TWB_XML, source_path="amazon.twb")
    inv = extract_inventory(doc)
    normalized = normalize_inventory(inv)

    ds = normalized.datasources[0]
    field_labels = {f.label for f in ds.fields}

    assert "Region" in field_labels
    assert "Ship Date" in field_labels
    assert "Units Sold" in field_labels


@pytest.mark.unit
def test_backfilled_fields_appear_in_semantic_graph():
    """Backfilled fields must have nodes and edges in the semantic graph."""
    from tableau_migrate.tableau_parser.parser import parse_xml
    from tableau_migrate.inventory.extractor import extract_inventory
    from tableau_migrate.semantic.normalize import normalize_inventory
    from tableau_migrate.semantic.graph import build_graph

    doc = parse_xml(_FEDERATED_TWB_XML, source_path="amazon.twb")
    inv = extract_inventory(doc)
    normalized = normalize_inventory(inv)
    graph = build_graph(normalized)

    field_node_names = {n.name for n in graph.nodes if n.type == "field"}

    assert "region" in field_node_names
    assert "ship_date" in field_node_names
    assert "units_sold" in field_node_names

    # Worksheet→field edges should exist for the backfilled fields
    ws_edges = [e for e in graph.edges if e.type == "worksheet_uses_field"]
    ws_target_ids = {e.target for e in ws_edges}

    # Get the field IDs for the backfilled fields
    backfill_field_ids = {
        n.id for n in graph.nodes
        if n.type == "field" and n.name in ("region", "ship_date", "units_sold")
    }
    assert backfill_field_ids.issubset(ws_target_ids), (
        "Backfilled fields should have worksheet_uses_field edges"
    )
