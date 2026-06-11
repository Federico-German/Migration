"""Tests for extractor changes (tasks 1.3, 1.5, 3.3, 5.3, 5.5).

RED phase: these tests must fail before implementation.
"""
from __future__ import annotations


# ---------------------------------------------------------------------------
# Shared XML helpers
# ---------------------------------------------------------------------------

_MULTI_DS_TWB_XML = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='HR Attrition' version='21.2'>
  <datasources>
    <datasource name='attrition_data' caption='Attrition data'>
      <connection class='textscan' />
      <column name='[Age]' datatype='integer' role='dimension' />
    </datasource>
    <datasource name='Parameters' caption='Parameters'>
      <connection class='textscan' />
      <column name='[Age (bin) Parameter]' datatype='integer'
              role='dimension' param-domain-type='range' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Age Distribution'>
      <table>
        <view>
          <datasource-dependencies datasource='attrition_data'>
            <column name='[Age]' datatype='integer' role='dimension' />
          </datasource-dependencies>
          <datasource-dependencies datasource='Parameters'>
            <column name='[Age (bin) Parameter]' datatype='integer'
                    role='dimension' />
          </datasource-dependencies>
        </view>
      </table>
    </worksheet>
  </worksheets>
  <dashboards/>
</workbook>"""


# ---------------------------------------------------------------------------
# 1.3 RED: _extract_worksheets populates fields_by_datasource
# ---------------------------------------------------------------------------

class TestExtractWorksheetFieldsByDatasource:
    def test_fields_by_datasource_populated_from_multiple_deps(self):
        """fields_by_datasource must map each datasource to its own fields."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_MULTI_DS_TWB_XML, source_path="hr.twb")
        inv = extract_inventory(doc)

        ws = inv.worksheets[0]
        assert "attrition_data" in ws.fields_by_datasource
        assert "Parameters" in ws.fields_by_datasource

    def test_attrition_fields_attributed_correctly(self):
        """[Age] must be under attrition_data, not Parameters."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_MULTI_DS_TWB_XML, source_path="hr.twb")
        inv = extract_inventory(doc)

        ws = inv.worksheets[0]
        attrition_names = {
            f.name for f in ws.fields_by_datasource["attrition_data"]}
        assert "[Age]" in attrition_names
        assert "[Age (bin) Parameter]" not in attrition_names

    def test_parameter_fields_attributed_correctly(self):
        """[Age (bin) Parameter] must be under Parameters, not attrition_data."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_MULTI_DS_TWB_XML, source_path="hr.twb")
        inv = extract_inventory(doc)

        ws = inv.worksheets[0]
        param_names = {f.name for f in ws.fields_by_datasource["Parameters"]}
        assert "[Age (bin) Parameter]" in param_names
        assert "[Age]" not in param_names

    def test_used_fields_union_contains_all(self):
        """used_fields must be the union of all datasource fields."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_MULTI_DS_TWB_XML, source_path="hr.twb")
        inv = extract_inventory(doc)

        ws = inv.worksheets[0]
        all_names = {f.name for f in ws.used_fields}
        assert "[Age]" in all_names
        assert "[Age (bin) Parameter]" in all_names


# ---------------------------------------------------------------------------
# 1.5 RED: _backfill_fields_from_worksheets respects datasource boundaries
# ---------------------------------------------------------------------------

_BACKFILL_TWB_XML = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='HR' version='21.2'>
  <datasources>
    <datasource name='main_ds' caption='Main DS'>
      <connection class='textscan' />
    </datasource>
    <datasource name='Parameters' caption='Parameters'>
      <connection class='textscan' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasource-dependencies datasource='main_ds'>
            <column name='[Age]' datatype='integer' role='dimension' />
          </datasource-dependencies>
          <datasource-dependencies datasource='Parameters'>
            <column name='[Age (bin) Parameter]' datatype='integer'
                    role='dimension' />
          </datasource-dependencies>
        </view>
      </table>
    </worksheet>
  </worksheets>
  <dashboards/>
</workbook>"""


class TestBackfillDatasourceProvenance:
    def test_age_backfilled_only_to_main_ds(self):
        """[Age] from main_ds dependency must be backfilled only to main_ds."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_BACKFILL_TWB_XML, source_path="hr.twb")
        inv = extract_inventory(doc)

        main_ds = next(ds for ds in inv.datasources if ds.name == "main_ds")
        param_ds = next(
            ds for ds in inv.datasources if ds.name == "Parameters")

        main_field_names = {f.name for f in main_ds.fields}
        param_field_names = {f.name for f in param_ds.fields}

        assert "[Age]" in main_field_names
        assert "[Age]" not in param_field_names

    def test_parameter_backfilled_only_to_parameters_ds(self):
        """[Age (bin) Parameter] must NOT appear in main_ds after backfill."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_BACKFILL_TWB_XML, source_path="hr.twb")
        inv = extract_inventory(doc)

        main_ds = next(ds for ds in inv.datasources if ds.name == "main_ds")
        main_field_names = {f.name for f in main_ds.fields}

        assert "[Age (bin) Parameter]" not in main_field_names

    def test_parameters_ds_does_not_receive_main_ds_fields(self):
        """Parameters datasource must only get its own fields after backfill."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_BACKFILL_TWB_XML, source_path="hr.twb")
        inv = extract_inventory(doc)

        param_ds = next(
            ds for ds in inv.datasources if ds.name == "Parameters")
        # The Parameters datasource has no declared columns and only
        # [Age (bin) Parameter] from its own dependency.
        param_field_names = {f.name for f in param_ds.fields}
        # Should NOT have [Age] leaked from main_ds
        assert "[Age]" not in param_field_names


# ---------------------------------------------------------------------------
# 3.3 RED: extractor captures bin attrs from <calculation> elements
# ---------------------------------------------------------------------------

_BIN_CALC_TWB_XML = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='HR' version='21.2'>
  <datasources>
    <datasource name='hr_data' caption='HR Data'>
      <connection class='textscan' />
      <column name='[Monthly Income (bin)]' datatype='integer' role='dimension'>
        <calculation class='bin' formula='[MonthlyIncome]' peg='0' size='5297' />
      </column>
      <column name='[Age (bin)]' datatype='integer' role='dimension'>
        <calculation class='bin' formula='[Age]'
                     size-parameter='[Parameters].[Age (bin) Parameter]' />
      </column>
      <column name='[Profit Ratio]' datatype='real' role='measure'>
        <calculation formula='SUM([Profit]) / SUM([Sales])' />
      </column>
    </datasource>
  </datasources>
  <worksheets/>
  <dashboards/>
</workbook>"""


class TestExtractBinCalcMetadata:
    def test_static_bin_extraction(self):
        """Static bin calc must have calculation_class, bin_size, bin_peg."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_BIN_CALC_TWB_XML, source_path="hr.twb")
        inv = extract_inventory(doc)

        ds = inv.datasources[0]
        calc = next(
            c for c in ds.calculated_fields
            if c.name == "[Monthly Income (bin)]"
        )
        assert calc.calculation_class == "bin"
        assert calc.bin_size == 5297.0
        assert calc.bin_peg == 0.0
        assert calc.bin_size_parameter is None

    def test_dynamic_bin_extraction(self):
        """Dynamic bin calc must have bin_size_parameter, no bin_size."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_BIN_CALC_TWB_XML, source_path="hr.twb")
        inv = extract_inventory(doc)

        ds = inv.datasources[0]
        calc = next(
            c for c in ds.calculated_fields
            if c.name == "[Age (bin)]"
        )
        assert calc.calculation_class == "bin"
        assert calc.bin_size is None
        assert calc.bin_peg is None
        assert calc.bin_size_parameter == "[Parameters].[Age (bin) Parameter]"

    def test_non_bin_calc_has_none_bin_attrs(self):
        """Non-bin calculated fields must have None for all bin attrs."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_BIN_CALC_TWB_XML, source_path="hr.twb")
        inv = extract_inventory(doc)

        ds = inv.datasources[0]
        calc = next(
            c for c in ds.calculated_fields
            if c.name == "[Profit Ratio]"
        )
        assert calc.calculation_class is None
        assert calc.bin_size is None
        assert calc.bin_peg is None
        assert calc.bin_size_parameter is None


# ---------------------------------------------------------------------------
# 5.3 RED: extractor captures derivation from worksheet <column> elements
# ---------------------------------------------------------------------------

_DERIVATION_TWB_XML = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='HR' version='21.2'>
  <datasources>
    <datasource name='hr_data' caption='HR Data'>
      <connection class='textscan' />
      <column name='[Monthly Income]' datatype='real' role='measure' />
      <column name='[Age]' datatype='integer' role='dimension' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasource-dependencies datasource='hr_data'>
            <column name='[Monthly Income]' datatype='real' role='measure'
                    derivation='Avg' />
            <column name='[Age]' datatype='integer' role='dimension' />
          </datasource-dependencies>
        </view>
      </table>
    </worksheet>
  </worksheets>
  <dashboards/>
</workbook>"""


class TestExtractDerivation:
    def test_derivation_captured_in_field_ref(self):
        """FieldRef in fields_by_datasource must carry derivation attribute."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_DERIVATION_TWB_XML, source_path="hr.twb")
        inv = extract_inventory(doc)

        ws = inv.worksheets[0]
        fields = ws.fields_by_datasource.get("hr_data", [])
        income_field = next(f for f in fields if f.name == "[Monthly Income]")
        assert income_field.derivation == "Avg"

    def test_missing_derivation_defaults_to_none(self):
        """FieldRef without derivation attribute must have derivation=None."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_DERIVATION_TWB_XML, source_path="hr.twb")
        inv = extract_inventory(doc)

        ws = inv.worksheets[0]
        fields = ws.fields_by_datasource.get("hr_data", [])
        age_field = next(f for f in fields if f.name == "[Age]")
        assert age_field.derivation is None


# ---------------------------------------------------------------------------
# 5.5 RED: _backfill_fields_from_worksheets enriches with derivation
# ---------------------------------------------------------------------------

_DERIVATION_BACKFILL_XML = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='HR' version='21.2'>
  <datasources>
    <datasource name='hr_data' caption='HR Data'>
      <connection class='textscan' />
      <column name='[Monthly Income]' datatype='real' role='measure' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasource-dependencies datasource='hr_data'>
            <column name='[Monthly Income]' datatype='real' role='measure'
                    derivation='Avg' />
          </datasource-dependencies>
        </view>
      </table>
    </worksheet>
  </worksheets>
  <dashboards/>
</workbook>"""


class TestBackfillDerivation:
    def test_derivation_enriches_existing_field_when_aggregation_is_none(self):
        """When a datasource field has aggregation=None, backfill sets its
        aggregation from the worksheet derivation value."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_DERIVATION_BACKFILL_XML, source_path="hr.twb")
        inv = extract_inventory(doc)

        ds = inv.datasources[0]
        income = next(f for f in ds.fields if f.name == "[Monthly Income]")
        # aggregation was None in the datasource column, derivation='Avg'
        # in worksheet => aggregation should be set to 'Avg'
        assert income.aggregation == "Avg"

    def test_derivation_does_not_override_existing_aggregation(self):
        """When aggregation is already set on a datasource field, derivation
        must NOT override it."""
        xml = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='HR' version='21.2'>
  <datasources>
    <datasource name='hr_data' caption='HR Data'>
      <connection class='textscan' />
      <column name='[Monthly Income]' datatype='real' role='measure'
              aggregation='Sum' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasource-dependencies datasource='hr_data'>
            <column name='[Monthly Income]' datatype='real' role='measure'
                    derivation='Avg' />
          </datasource-dependencies>
        </view>
      </table>
    </worksheet>
  </worksheets>
  <dashboards/>
</workbook>"""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(xml, source_path="hr.twb")
        inv = extract_inventory(doc)

        ds = inv.datasources[0]
        income = next(f for f in ds.fields if f.name == "[Monthly Income]")
        # Existing Sum aggregation must be preserved
        assert income.aggregation == "Sum"


# ---------------------------------------------------------------------------
# HR-006 RED: extractor reads derivation from <column-instance> elements
# ---------------------------------------------------------------------------

_COLUMN_INSTANCE_TWB_XML = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='HR' version='21.2'>
  <datasources>
    <datasource name='hr_data' caption='HR Data'>
      <connection class='textscan' />
      <column name='[Age]' datatype='integer' role='measure' />
      <column name='[Salary]' datatype='real' role='measure' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasource-dependencies datasource='hr_data'>
            <column name='[Age]' datatype='integer' role='measure' />
            <column name='[Salary]' datatype='real' role='measure' />
            <column-instance name='[avg:Age:qk]' column='[Age]'
                             derivation='Avg' />
            <column-instance name='[sum:Salary:qk]' column='[Salary]'
                             derivation='Sum' />
          </datasource-dependencies>
        </view>
      </table>
    </worksheet>
  </worksheets>
  <dashboards/>
</workbook>"""


# ---------------------------------------------------------------------------
# Multiple <drill-paths> containers
# ---------------------------------------------------------------------------

_MULTI_DRILL_PATH_XML = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook version='21.2'>
  <datasources>
    <datasource name='ds' caption='DS'>
      <connection class='textscan' />
      <column name='[Region]' datatype='string' role='dimension' />
      <column name='[State]' datatype='string' role='dimension' />
      <column name='[City]' datatype='string' role='dimension' />
      <column name='[Category]' datatype='string' role='dimension' />
      <column name='[Sub-Category]' datatype='string' role='dimension' />
      <drill-paths>
        <drill-path name='Geography'>
          <field>[Region]</field>
          <field>[State]</field>
          <field>[City]</field>
        </drill-path>
      </drill-paths>
      <drill-paths>
        <drill-path name='Products'>
          <field>[Category]</field>
          <field>[Sub-Category]</field>
        </drill-path>
      </drill-paths>
    </datasource>
  </datasources>
  <worksheets/>
  <dashboards/>
</workbook>"""


class TestMultipleDrillPathContainers:
    def test_all_drill_paths_extracted(self):
        """Multiple <drill-paths> containers must all be extracted."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(
            _MULTI_DRILL_PATH_XML, source_path="test.twb"
        )
        inv = extract_inventory(doc)
        ds = inv.datasources[0]
        names = [dp.name for dp in ds.drill_paths]
        assert "Geography" in names
        assert "Products" in names
        assert len(ds.drill_paths) == 2


# ---------------------------------------------------------------------------
# 1.1 RED: WorksheetInventory has mark_type Optional[str] field
# ---------------------------------------------------------------------------

class TestWorksheetInventoryMarkTypeField:
    def test_mark_type_field_exists_and_defaults_to_none(self):
        """WorksheetInventory must have mark_type attribute defaulting to None."""
        from tableau_migrate.inventory.models import WorksheetInventory

        ws = WorksheetInventory(name="Sheet 1")
        assert hasattr(ws, "mark_type")
        assert ws.mark_type is None

    def test_mark_type_can_be_set(self):
        """WorksheetInventory must accept a string mark_type value."""
        from tableau_migrate.inventory.models import WorksheetInventory

        ws = WorksheetInventory(name="Sheet 1", mark_type="Bar")
        assert ws.mark_type == "Bar"


# ---------------------------------------------------------------------------
# 1.3 RED: _extract_worksheets reads <mark class="..."> per worksheet
# ---------------------------------------------------------------------------

_MARK_TYPE_TWB_XML = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='Test' version='21.2'>
  <datasources>
    <datasource name='ds1' caption='DS1'>
      <connection class='textscan' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Bar Chart'>
      <table>
        <view>
          <datasource-dependencies datasource='ds1'>
            <column name='[Sales]' datatype='real' role='measure' />
          </datasource-dependencies>
        </view>
        <style>
          <mark class='Bar' />
        </style>
      </table>
    </worksheet>
    <worksheet name='Pie Chart'>
      <table>
        <view>
          <datasource-dependencies datasource='ds1'>
            <column name='[Sales]' datatype='real' role='measure' />
          </datasource-dependencies>
        </view>
        <style>
          <mark class='Pie' />
        </style>
      </table>
    </worksheet>
    <worksheet name='Auto Chart'>
      <table>
        <view>
          <datasource-dependencies datasource='ds1'>
            <column name='[Sales]' datatype='real' role='measure' />
          </datasource-dependencies>
        </view>
        <style>
          <mark class='Automatic' />
        </style>
      </table>
    </worksheet>
    <worksheet name='No Mark'>
      <table>
        <view>
          <datasource-dependencies datasource='ds1'>
            <column name='[Sales]' datatype='real' role='measure' />
          </datasource-dependencies>
        </view>
      </table>
    </worksheet>
    <worksheet name='Empty Mark Class'>
      <table>
        <view>
          <datasource-dependencies datasource='ds1'>
            <column name='[Sales]' datatype='real' role='measure' />
          </datasource-dependencies>
        </view>
        <style>
          <mark />
        </style>
      </table>
    </worksheet>
  </worksheets>
  <dashboards/>
</workbook>"""


class TestExtractWorksheetMarkType:
    def test_bar_mark_type_extracted(self):
        """Worksheet with <mark class='Bar'> must have mark_type='Bar'."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_MARK_TYPE_TWB_XML, source_path="test.twb")
        inv = extract_inventory(doc)

        ws = next(w for w in inv.worksheets if w.name == "Bar Chart")
        assert ws.mark_type == "Bar"

    def test_pie_mark_type_extracted(self):
        """Worksheet with <mark class='Pie'> must have mark_type='Pie'."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_MARK_TYPE_TWB_XML, source_path="test.twb")
        inv = extract_inventory(doc)

        ws = next(w for w in inv.worksheets if w.name == "Pie Chart")
        assert ws.mark_type == "Pie"

    def test_automatic_mark_type_extracted(self):
        """Worksheet with <mark class='Automatic'> must have mark_type='Automatic'."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_MARK_TYPE_TWB_XML, source_path="test.twb")
        inv = extract_inventory(doc)

        ws = next(w for w in inv.worksheets if w.name == "Auto Chart")
        assert ws.mark_type == "Automatic"

    def test_missing_mark_element_produces_none(self):
        """Worksheet with no <mark> element must have mark_type=None."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_MARK_TYPE_TWB_XML, source_path="test.twb")
        inv = extract_inventory(doc)

        ws = next(w for w in inv.worksheets if w.name == "No Mark")
        assert ws.mark_type is None

    def test_mark_without_class_attribute_produces_none(self):
        """<mark> element without class attribute must yield mark_type=None."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_MARK_TYPE_TWB_XML, source_path="test.twb")
        inv = extract_inventory(doc)

        ws = next(w for w in inv.worksheets if w.name == "Empty Mark Class")
        assert ws.mark_type is None


# ---------------------------------------------------------------------------
# 1.5 RED: HR Attrition fixture has known mark types per worksheet
# ---------------------------------------------------------------------------

class TestHRFixtureMarkTypes:
    def test_hr_attrition_bar_worksheets(self):
        """Attrition by Gender and similar bar worksheets must have mark_type='Bar'."""
        from tableau_migrate.ingestion.loader import load_workbook
        from tableau_migrate.inventory.extractor import extract_inventory

        inv = extract_inventory(load_workbook(
            "tests/fixtures/HR Attrition Analysis.twbx"
        ))
        ws_map = {ws.name: ws.mark_type for ws in inv.worksheets}

        assert ws_map.get("Attrition by Gender") == "Bar"
        assert ws_map.get("No. of employees by Age group") == "Bar"
        assert ws_map.get("Job role w department") == "Bar"

    def test_hr_attrition_pie_worksheets(self):
        """Department wise Attrition must have mark_type='Pie'."""
        from tableau_migrate.ingestion.loader import load_workbook
        from tableau_migrate.inventory.extractor import extract_inventory

        inv = extract_inventory(load_workbook(
            "tests/fixtures/HR Attrition Analysis.twbx"
        ))
        ws_map = {ws.name: ws.mark_type for ws in inv.worksheets}

        assert ws_map.get("Department wise Attrition") == "Pie"

    def test_hr_attrition_area_worksheet(self):
        """Income area plot must have mark_type='Area'."""
        from tableau_migrate.ingestion.loader import load_workbook
        from tableau_migrate.inventory.extractor import extract_inventory

        inv = extract_inventory(load_workbook(
            "tests/fixtures/HR Attrition Analysis.twbx"
        ))
        ws_map = {ws.name: ws.mark_type for ws in inv.worksheets}

        assert ws_map.get("Income area plot") == "Area"

    def test_hr_attrition_square_worksheet(self):
        """Job Satisfaction must have mark_type='Square'."""
        from tableau_migrate.ingestion.loader import load_workbook
        from tableau_migrate.inventory.extractor import extract_inventory

        inv = extract_inventory(load_workbook(
            "tests/fixtures/HR Attrition Analysis.twbx"
        ))
        ws_map = {ws.name: ws.mark_type for ws in inv.worksheets}

        assert ws_map.get("Job Satisfaction") == "Square"


class TestColumnInstanceDerivation:
    def test_column_instance_derivation_enriches_field(self):
        """<column-instance derivation='Avg'> on [Age] must set aggregation on
        the datasource [Age] field after backfill."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_COLUMN_INSTANCE_TWB_XML, source_path="hr.twb")
        inv = extract_inventory(doc)

        ds = inv.datasources[0]
        age = next(f for f in ds.fields if f.name == "[Age]")
        assert age.aggregation == "Avg", (
            f"Expected 'Avg', got {age.aggregation!r}"
        )

    def test_column_instance_sum_derivation(self):
        """<column-instance derivation='Sum'> must set aggregation='Sum'."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = parse_xml(_COLUMN_INSTANCE_TWB_XML, source_path="hr.twb")
        inv = extract_inventory(doc)

        ds = inv.datasources[0]
        salary = next(f for f in ds.fields if f.name == "[Salary]")
        assert salary.aggregation == "Sum"
