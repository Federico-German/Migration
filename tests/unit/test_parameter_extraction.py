"""Tests for parameter extraction in inventory/extractor.py (tasks 3.1, 3.3)."""
import xml.etree.ElementTree as ET

from tableau_migrate.inventory.extractor import _extract_datasources
from tableau_migrate.inventory.models import ParameterInventory


def _make_root(xml_str: str) -> ET.Element:
    return ET.fromstring(xml_str)


# ---------------------------------------------------------------------------
# 3.1 Parameter extraction tests
# ---------------------------------------------------------------------------

RANGE_PARAM_XML = """
<workbook>
  <datasources>
    <datasource name='Parameters' caption='Parameters'>
      <column caption='Sales Threshold' datatype='integer' name='[Parameter 1]'
              param-domain-type='range' role='measure' type='quantitative' value='500'>
        <range granularity='1' max='10000' min='0' />
      </column>
    </datasource>
  </datasources>
</workbook>
"""

LIST_PARAM_XML = """
<workbook>
  <datasources>
    <datasource name='Parameters' caption='Parameters'>
      <column caption='Select Region' datatype='string' name='[Parameter 2]'
              param-domain-type='list' role='dimension' type='nominal' value='East'>
        <members>
          <member alias='East' value='East' />
          <member alias='West' value='West' />
        </members>
      </column>
    </datasource>
  </datasources>
</workbook>
"""

ALL_DOMAIN_XML = """
<workbook>
  <datasources>
    <datasource name='Parameters' caption='Parameters'>
      <column caption='Free Text' datatype='string' name='[Parameter 4]'
              param-domain-type='all' role='dimension' type='nominal' value='default' />
    </datasource>
  </datasources>
</workbook>
"""

MIXED_XML = """
<workbook>
  <datasources>
    <datasource name='salesdata' caption='Sales Data'>
      <connection class='textscan' dbname='/data/sales.csv' server='' />
      <column datatype='real' name='[Sales]' role='measure' type='quantitative' />
      <column datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column datatype='string' name='[Calc]' role='dimension' type='nominal'>
        <calculation class='tableau' formula='[Sales] + 1' />
      </column>
      <column caption='Threshold' datatype='integer' name='[Parameter 1]'
              param-domain-type='range' role='measure' type='quantitative' value='100' />
    </datasource>
  </datasources>
</workbook>
"""


class TestParameterExtraction:
    def test_range_parameter_detected(self):
        root = _make_root(RANGE_PARAM_XML)
        warnings = []
        datasources = _extract_datasources(root, warnings)
        assert len(datasources) == 1
        ds = datasources[0]
        assert len(ds.parameters) == 1
        p = ds.parameters[0]
        assert isinstance(p, ParameterInventory)
        assert p.name == "[Parameter 1]"
        assert p.domain_type == "range"
        assert p.caption == "Sales Threshold"
        assert p.datatype == "integer"

    def test_range_parameter_excluded_from_fields(self):
        root = _make_root(RANGE_PARAM_XML)
        warnings = []
        datasources = _extract_datasources(root, warnings)
        ds = datasources[0]
        assert len(ds.fields) == 0
        assert len(ds.calculated_fields) == 0

    def test_list_parameter_detected(self):
        root = _make_root(LIST_PARAM_XML)
        warnings = []
        datasources = _extract_datasources(root, warnings)
        ds = datasources[0]
        assert len(ds.parameters) == 1
        p = ds.parameters[0]
        assert p.domain_type == "list"
        assert p.name == "[Parameter 2]"

    def test_list_parameter_excluded_from_fields(self):
        root = _make_root(LIST_PARAM_XML)
        warnings = []
        datasources = _extract_datasources(root, warnings)
        ds = datasources[0]
        assert len(ds.fields) == 0
        assert len(ds.calculated_fields) == 0

    def test_all_domain_parameter_detected(self):
        root = _make_root(ALL_DOMAIN_XML)
        warnings = []
        datasources = _extract_datasources(root, warnings)
        ds = datasources[0]
        assert len(ds.parameters) == 1
        p = ds.parameters[0]
        assert p.domain_type == "all"

    def test_regular_columns_unchanged(self):
        root = _make_root(MIXED_XML)
        warnings = []
        datasources = _extract_datasources(root, warnings)
        ds = datasources[0]
        field_names = [f.name for f in ds.fields]
        calc_names = [c.name for c in ds.calculated_fields]
        assert "[Sales]" in field_names
        assert "[Region]" in field_names
        assert "[Calc]" in calc_names

    def test_parameter_excluded_from_fields_in_mixed(self):
        root = _make_root(MIXED_XML)
        warnings = []
        datasources = _extract_datasources(root, warnings)
        ds = datasources[0]
        field_names = [f.name for f in ds.fields]
        assert "[Parameter 1]" not in field_names
        assert len(ds.parameters) == 1
        assert ds.parameters[0].name == "[Parameter 1]"


# ---------------------------------------------------------------------------
# 3.3 No LLM calls during parameter extraction (sentinel check)
# ---------------------------------------------------------------------------

class TestNoLLMDuringExtraction:
    def test_no_llm_calls(self, monkeypatch):
        import tableau_migrate.inventory.extractor as extractor_mod
        calls = []

        class _Sentinel:
            def __getattr__(self, name):
                calls.append(name)
                return lambda *a, **kw: None

        monkeypatch.setattr(extractor_mod, "_llm_provider",
                            _Sentinel(), raising=False)

        root = _make_root(RANGE_PARAM_XML)
        _extract_datasources(root, [])
        assert calls == [], f"Unexpected LLM calls: {calls}"
