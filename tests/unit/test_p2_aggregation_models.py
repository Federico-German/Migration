"""RED tests for P2: aggregation field in inventory and semantic models (tasks 1.1-1.6)."""
from __future__ import annotations

# ---------------------------------------------------------------------------
# 1.1 RED: FieldRef and CalculatedFieldInventory accept aggregation field
# ---------------------------------------------------------------------------


class TestFieldRefAggregation:
    """Task 1.1: FieldRef accepts aggregation optional field."""

    def test_field_ref_has_aggregation_attribute(self):
        from tableau_migrate.inventory.models import FieldRef
        f = FieldRef(name="[Sales]", datatype="real",
                     role="measure", aggregation="Sum")
        assert f.aggregation == "Sum"

    def test_field_ref_aggregation_defaults_to_none(self):
        from tableau_migrate.inventory.models import FieldRef
        f = FieldRef(name="[Sales]", datatype="real", role="measure")
        assert f.aggregation is None

    def test_field_ref_aggregation_accepts_none_explicitly(self):
        from tableau_migrate.inventory.models import FieldRef
        f = FieldRef(name="[Sales]", datatype="real", aggregation=None)
        assert f.aggregation is None


class TestCalculatedFieldInventoryAggregation:
    """Task 1.1: CalculatedFieldInventory accepts aggregation optional field."""

    def test_calc_field_has_aggregation_attribute(self):
        from tableau_migrate.inventory.models import CalculatedFieldInventory
        c = CalculatedFieldInventory(
            name="[Profit Ratio]",
            formula="SUM([Profit]) / SUM([Sales])",
            aggregation="Count",
        )
        assert c.aggregation == "Count"

    def test_calc_field_aggregation_defaults_to_none(self):
        from tableau_migrate.inventory.models import CalculatedFieldInventory
        c = CalculatedFieldInventory(
            name="[Profit Ratio]",
            formula="SUM([Profit]) / SUM([Sales])",
        )
        assert c.aggregation is None

    def test_calc_field_aggregation_various_values(self):
        from tableau_migrate.inventory.models import CalculatedFieldInventory
        for agg in ("Sum", "Avg", "Count", "Min", "Max", "CountD"):
            c = CalculatedFieldInventory(
                name="[f]", formula="x", aggregation=agg)
            assert c.aggregation == agg


# ---------------------------------------------------------------------------
# 1.3 RED: extractor.py populates aggregation from <column aggregation="...">
# ---------------------------------------------------------------------------

class TestExtractorAggregation:
    """Task 1.3: extractor populates aggregation from XML column element."""

    def _parse_and_extract(self, xml_bytes):
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory
        doc = parse_xml(xml_bytes, source_path="test.twb")
        return extract_inventory(doc)

    def test_field_ref_aggregation_populated_from_xml(self):
        xml = b"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2023.1.0' version='21.2'>
  <datasources>
    <datasource name='ds1' inline='true'>
      <connection class='postgres' />
      <column datatype='real' name='[Sales]' role='measure' aggregation='Sum' />
    </datasource>
  </datasources>
</workbook>"""
        inv = self._parse_and_extract(xml)
        ds = inv.datasources[0]
        sales = next(f for f in ds.fields if f.name == "[Sales]")
        assert sales.aggregation == "Sum"

    def test_field_ref_aggregation_defaults_to_none_when_absent(self):
        xml = b"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2023.1.0' version='21.2'>
  <datasources>
    <datasource name='ds1' inline='true'>
      <connection class='postgres' />
      <column datatype='string' name='[City]' role='dimension' />
    </datasource>
  </datasources>
</workbook>"""
        inv = self._parse_and_extract(xml)
        ds = inv.datasources[0]
        city = next(f for f in ds.fields if f.name == "[City]")
        assert city.aggregation is None

    def test_calculated_field_aggregation_populated_from_xml(self):
        xml = b"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2023.1.0' version='21.2'>
  <datasources>
    <datasource name='ds1' inline='true'>
      <connection class='postgres' />
      <column datatype='integer' name='[Order Count]' role='measure' aggregation='Count'>
        <calculation class='tableau' formula='COUNT([Order ID])' />
      </column>
    </datasource>
  </datasources>
</workbook>"""
        inv = self._parse_and_extract(xml)
        ds = inv.datasources[0]
        assert len(ds.calculated_fields) == 1
        assert ds.calculated_fields[0].aggregation == "Count"

    def test_calculated_field_aggregation_none_when_absent(self):
        xml = b"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2023.1.0' version='21.2'>
  <datasources>
    <datasource name='ds1' inline='true'>
      <connection class='postgres' />
      <column datatype='real' name='[Profit Ratio]' role='measure'>
        <calculation class='tableau' formula='SUM([Profit]) / SUM([Sales])' />
      </column>
    </datasource>
  </datasources>
</workbook>"""
        inv = self._parse_and_extract(xml)
        ds = inv.datasources[0]
        assert ds.calculated_fields[0].aggregation is None

    def test_aggregation_various_values_extracted(self):
        for agg in ("Sum", "Avg", "Count", "Min", "Max"):
            xml = f"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2023.1.0' version='21.2'>
  <datasources>
    <datasource name='ds1' inline='true'>
      <connection class='postgres' />
      <column datatype='real' name='[Val]' role='measure' aggregation='{agg}' />
    </datasource>
  </datasources>
</workbook>""".encode()
            inv = self._parse_and_extract(xml)
            f = inv.datasources[0].fields[0]
            assert f.aggregation == agg, f"Expected {agg}, got {f.aggregation}"


# ---------------------------------------------------------------------------
# 1.5 RED: NormalizedField carries aggregation through normalization
# ---------------------------------------------------------------------------

class TestNormalizedFieldAggregation:
    """Task 1.5: NormalizedField carries aggregation through normalization."""

    def test_normalized_field_has_aggregation_attribute(self):
        from tableau_migrate.semantic.models import NormalizedField
        from tableau_migrate.semantic.normalize import generate_id
        fid = generate_id("field", "sales", "ds_abc")
        f = NormalizedField(
            id=fid, name="sales", label="Sales",
            datatype="real", role="measure", aggregation="Sum",
        )
        assert f.aggregation == "Sum"

    def test_normalized_field_aggregation_defaults_to_none(self):
        from tableau_migrate.semantic.models import NormalizedField
        from tableau_migrate.semantic.normalize import generate_id
        fid = generate_id("field", "city", "ds_abc")
        f = NormalizedField(id=fid, name="city",
                            label="City", datatype="string")
        assert f.aggregation is None

    def test_aggregation_propagates_through_normalize_inventory(self):
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory
        from tableau_migrate.semantic.normalize import normalize_inventory

        xml = b"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2023.1.0' version='21.2'>
  <datasources>
    <datasource name='ds1' caption='DS One' inline='true'>
      <connection class='postgres' />
      <column datatype='real' name='[Sales]' role='measure' aggregation='Sum' />
      <column datatype='string' name='[City]' role='dimension' />
    </datasource>
  </datasources>
</workbook>"""
        doc = parse_xml(xml, source_path="test.twb")
        inv = extract_inventory(doc)
        normalized = normalize_inventory(inv)
        ds = normalized.datasources[0]

        sales = next(f for f in ds.fields if f.name == "sales")
        city = next(f for f in ds.fields if f.name == "city")
        assert sales.aggregation == "Sum"
        assert city.aggregation is None

    def test_calculated_field_aggregation_propagates(self):
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory
        from tableau_migrate.semantic.normalize import normalize_inventory

        xml = b"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2023.1.0' version='21.2'>
  <datasources>
    <datasource name='ds1' caption='DS One' inline='true'>
      <connection class='postgres' />
      <column datatype='integer' name='[Order Count]' role='measure' aggregation='Count'>
        <calculation class='tableau' formula='COUNT([Order ID])' />
      </column>
    </datasource>
  </datasources>
</workbook>"""
        doc = parse_xml(xml, source_path="test.twb")
        inv = extract_inventory(doc)
        normalized = normalize_inventory(inv)
        ds = normalized.datasources[0]
        order_count = next(
            f for f in ds.fields if "order_count" in f.name or "count" in f.name)
        assert order_count.aggregation == "Count"
