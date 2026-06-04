"""RED tests for P2: caption-first naming for calculated fields (tasks 2.1-2.2)."""
from __future__ import annotations


# ---------------------------------------------------------------------------
# 2.1 RED: calculated field with caption normalizes to caption-based name
# ---------------------------------------------------------------------------

class TestCaptionFirstNaming:
    """Task 2.1-2.2: calculated fields use caption for naming when available."""

    def _make_normalized_ds(self, calc_fields):
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import extract_inventory
        from tableau_migrate.semantic.normalize import normalize_inventory

        col_elements = ""
        for cf in calc_fields:
            caption_attr = (
                f' caption="{cf["caption"]}"' if cf.get("caption") else ""
            )
            col_elements += (
                f'<column datatype="real" name="{cf["name"]}"'
                f' role="measure"{caption_attr}>'
                f'<calculation class="tableau" formula="{cf["formula"]}" />'
                f"</column>\n"
            )
        xml = f"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2023.1.0' version='21.2'>
  <datasources>
    <datasource name='ds1' caption='DS One' inline='true'>
      <connection class='postgres' />
      {col_elements}
    </datasource>
  </datasources>
</workbook>""".encode()
        doc = parse_xml(xml, source_path="test.twb")
        inv = extract_inventory(doc)
        return normalize_inventory(inv).datasources[0]

    def test_caption_used_as_field_name(self):
        """2.1: caption='Profit Ratio' → name='profit_ratio'."""
        ds = self._make_normalized_ds([{
            "name": "[Calculation_1151795661855404035]",
            "caption": "Profit Ratio",
            "formula": "SUM([Profit]) / SUM([Sales])",
        }])
        names = [f.name for f in ds.fields]
        assert "profit_ratio" in names, f"Expected profit_ratio, got {names}"

    def test_caption_used_as_label(self):
        """2.1: caption='Profit Ratio' → label='Profit Ratio'."""
        ds = self._make_normalized_ds([{
            "name": "[Calculation_1151795661855404035]",
            "caption": "Profit Ratio",
            "formula": "SUM([Profit]) / SUM([Sales])",
        }])
        labels = [f.label for f in ds.fields]
        assert "Profit Ratio" in labels, f"Expected 'Profit Ratio' in {labels}"

    def test_internal_name_not_used_when_caption_present(self):
        """2.1: internal Tableau name is NOT used when caption is present."""
        ds = self._make_normalized_ds([{
            "name": "[Calculation_1151795661855404035]",
            "caption": "Profit Ratio",
            "formula": "SUM([Profit]) / SUM([Sales])",
        }])
        names = [f.name for f in ds.fields]
        assert not any("calculation_" in n for n in names), (
            f"Internal name leaked into: {names}"
        )

    def test_name_fallback_when_caption_is_none(self):
        """2.2: when caption is None, fall back to normalizing .name."""
        ds = self._make_normalized_ds([{
            "name": "[Calculation_123]",
            "caption": None,
            "formula": "SUM([Sales])",
        }])
        names = [f.name for f in ds.fields]
        assert "calculation_123" in names, (
            f"Expected calculation_123, got {names}"
        )

    def test_mixed_caption_and_no_caption(self):
        """2.1+2.2: mix of captioned and uncaptioned fields both normalize correctly."""
        ds = self._make_normalized_ds([
            {
                "name": "[Calculation_999]",
                "caption": "Revenue Growth",
                "formula": "[Sales] - [Prev Sales]",
            },
            {
                "name": "[Calculation_888]",
                "caption": None,
                "formula": "SUM([Profit])",
            },
        ])
        names = [f.name for f in ds.fields]
        assert "revenue_growth" in names, f"Missing revenue_growth in {names}"
        assert "calculation_888" in names, f"Missing calculation_888 in {names}"
