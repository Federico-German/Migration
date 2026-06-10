"""Unit tests for extract_datasource_file() — standalone TDS extraction."""
from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest

from tableau_migrate.ingestion.errors import TableauParseError
from tableau_migrate.inventory.extractor import extract_datasource_file
from tableau_migrate.inventory.models import DatasourceInventory
from tableau_migrate.tableau_parser.document import TableauDocument


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _doc(xml_str: str, source_path: str = "test.tds") -> TableauDocument:
    return TableauDocument(
        root=ET.fromstring(xml_str),
        source_path=source_path,
    )


_FULL_TDS = """
<datasource name='federated.abc123' caption='Sales Data' version='18.1'>
  <connection class='snowflake' dbname='ANALYTICS' server='acme.snowflake.com'>
    <relation name='Orders' table='[dbo].[orders]' type='table' />
  </connection>
  <column caption='Revenue' datatype='real' name='[Revenue]' role='measure'
          aggregation='Sum' />
  <column caption='Category' datatype='string' name='[Category]' role='dimension' />
  <column caption='Profit Ratio' datatype='real' name='[Profit Ratio]' role='measure'>
    <calculation class='tableau' formula='[Profit] / [Revenue]' />
  </column>
  <column caption='Region Filter' datatype='string' name='[Region Filter]'
          param-domain-type='list' value='East' />
  <drill-paths>
    <drill-path name='Location Hierarchy'>
      <field>[Region]</field>
      <field>[State]</field>
    </drill-path>
  </drill-paths>
</datasource>
"""


# ---------------------------------------------------------------------------
# Happy paths
# ---------------------------------------------------------------------------


class TestExtractDatasourceFileFields:
    def test_returns_datasource_inventory(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        assert isinstance(result, DatasourceInventory)

    def test_name_from_datasource_element(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        assert result.name == "federated.abc123"

    def test_caption_from_datasource_element(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        assert result.caption == "Sales Data"

    def test_regular_fields_extracted(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        field_names = [f.name for f in result.fields]
        assert "[Revenue]" in field_names
        assert "[Category]" in field_names

    def test_field_datatype_extracted(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        revenue = next(f for f in result.fields if f.name == "[Revenue]")
        assert revenue.datatype == "real"

    def test_field_role_extracted(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        revenue = next(f for f in result.fields if f.name == "[Revenue]")
        assert revenue.role == "measure"

    def test_field_aggregation_extracted(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        revenue = next(f for f in result.fields if f.name == "[Revenue]")
        assert revenue.aggregation == "Sum"


class TestExtractDatasourceFileCalculatedFields:
    def test_calculated_fields_extracted(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        calc_names = [c.name for c in result.calculated_fields]
        assert "[Profit Ratio]" in calc_names

    def test_calculated_field_formula_extracted(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        pr = next(c for c in result.calculated_fields
                  if c.name == "[Profit Ratio]")
        assert pr.formula == "[Profit] / [Revenue]"

    def test_calculated_field_not_in_fields(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        field_names = [f.name for f in result.fields]
        assert "[Profit Ratio]" not in field_names


class TestExtractDatasourceFileParameters:
    def test_parameters_extracted(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        param_names = [p.name for p in result.parameters]
        assert "[Region Filter]" in param_names

    def test_parameter_not_in_fields(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        field_names = [f.name for f in result.fields]
        assert "[Region Filter]" not in field_names


class TestExtractDatasourceFileConnection:
    def test_connection_class_extracted(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        assert result.connection_class == "snowflake"

    def test_dbname_extracted(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        assert result.dbname == "ANALYTICS"

    def test_server_extracted(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        assert result.server == "acme.snowflake.com"


class TestExtractDatasourceFileDrillPaths:
    def test_drill_paths_extracted(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        assert len(result.drill_paths) == 1
        assert result.drill_paths[0].name == "Location Hierarchy"

    def test_drill_path_fields_extracted(self) -> None:
        doc = _doc(_FULL_TDS)
        result = extract_datasource_file(doc)
        dp = result.drill_paths[0]
        assert "[Region]" in dp.fields
        assert "[State]" in dp.fields


# ---------------------------------------------------------------------------
# Error path
# ---------------------------------------------------------------------------


class TestExtractDatasourceFileErrors:
    def test_workbook_root_raises_parse_error(self) -> None:
        doc = _doc("<workbook><datasources/></workbook>",
                   source_path="bad.tds")
        with pytest.raises(TableauParseError):
            extract_datasource_file(doc)

    def test_wrong_root_tag_message_mentions_datasource(self) -> None:
        doc = _doc("<workbook/>", source_path="bad.tds")
        with pytest.raises(TableauParseError, match="datasource"):
            extract_datasource_file(doc)
