"""RED tests for Tableau analytics feature detection.

Bug: Tableau's built-in analytics features (Forecast, Clustering,
Trend Lines) are silently ignored during migration. The tool reports
0 unsupported features even when these non-migratable features are
present in the workbook. A migration engineer would have no idea
these features exist in the dashboard.

Fix: Detect analytics features during worksheet extraction and surface
them as unsupported_features in the final report.
"""
from __future__ import annotations


# ---------------------------------------------------------------------------
# Extractor: analytics feature detection in worksheet XML
# ---------------------------------------------------------------------------


class TestAnalyticsFeatureDetection:
    """Detect Tableau analytics features in worksheet XML."""

    def test_forecast_detected_in_worksheet(self):
        """Worksheets with <forecast> elements should have
        analytics_features=['forecast']."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import (
            extract_inventory,
        )

        xml = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='FDI' version='21.2'>
  <datasources>
    <datasource name='ds1' caption='Data'>
      <connection class='textscan' />
      <column name='[Sales]' datatype='real' role='measure' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Trend Forecast'>
      <table>
        <view>
          <datasource-dependencies datasource='ds1'>
            <column name='[Sales]' datatype='real' role='measure' />
          </datasource-dependencies>
        </view>
        <panes>
          <pane>
            <forecast enabled='true' />
          </pane>
        </panes>
      </table>
    </worksheet>
  </worksheets>
</workbook>"""

        doc = parse_xml(xml, source_path="fdi.twb")
        inv = extract_inventory(doc)
        ws = inv.worksheets[0]

        assert hasattr(ws, "analytics_features"), (
            "WorksheetInventory must have analytics_features field"
        )
        assert "forecast" in ws.analytics_features

    def test_forecast_specification_detected(self):
        """Tableau Desktop uses <forecast-specification> (not
        <forecast>) — must also be detected."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import (
            extract_inventory,
        )

        xml = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='FDI' version='21.2'>
  <datasources>
    <datasource name='ds1' caption='Data'>
      <connection class='textscan' />
      <column name='[Sales]' datatype='real' role='measure' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Trend Forecast'>
      <table>
        <view>
          <datasource-dependencies datasource='ds1'>
            <column name='[Sales]' datatype='real' role='measure' />
          </datasource-dependencies>
        </view>
        <panes>
          <pane>
            <forecast-specification enabled='true'
              model-type='auto-season'
              range-type='auto' />
          </pane>
        </panes>
      </table>
    </worksheet>
  </worksheets>
</workbook>"""

        doc = parse_xml(xml, source_path="fdi.twb")
        inv = extract_inventory(doc)
        ws = inv.worksheets[0]

        assert "forecast" in ws.analytics_features

    def test_reference_line_detected_as_trend(self):
        """Tableau reference lines (<reference-line>) are analytics
        features with no LookML equivalent."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import (
            extract_inventory,
        )

        xml = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='Ref' version='21.2'>
  <datasources>
    <datasource name='ds1' caption='Data'>
      <connection class='textscan' />
      <column name='[Sales]' datatype='real' role='measure' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Variation'>
      <table>
        <view>
          <datasource-dependencies datasource='ds1'>
            <column name='[Sales]' datatype='real' role='measure' />
          </datasource-dependencies>
        </view>
        <panes>
          <pane>
            <reference-line formula='average'
              scope='per-cell' />
          </pane>
        </panes>
      </table>
    </worksheet>
  </worksheets>
</workbook>"""

        doc = parse_xml(xml, source_path="ref.twb")
        inv = extract_inventory(doc)
        ws = inv.worksheets[0]

        assert "trend_line" in ws.analytics_features

    def test_trend_line_detected_in_worksheet(self):
        """Worksheets with <trend-line> elements should have
        analytics_features=['trend_line']."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import (
            extract_inventory,
        )

        xml = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='Trends' version='21.2'>
  <datasources>
    <datasource name='ds1' caption='Data'>
      <connection class='textscan' />
      <column name='[Sales]' datatype='real' role='measure' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Trend View'>
      <table>
        <view>
          <datasource-dependencies datasource='ds1'>
            <column name='[Sales]' datatype='real' role='measure' />
          </datasource-dependencies>
        </view>
        <panes>
          <pane>
            <trend-line />
          </pane>
        </panes>
      </table>
    </worksheet>
  </worksheets>
</workbook>"""

        doc = parse_xml(xml, source_path="trends.twb")
        inv = extract_inventory(doc)
        ws = inv.worksheets[0]

        assert "trend_line" in ws.analytics_features

    def test_clustering_detected_from_adhoccluster_fields(self):
        """Worksheets using AdhocCluster:* fields should have
        analytics_features=['clustering']."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import (
            extract_inventory,
        )

        xml = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='Cluster' version='21.2'>
  <datasources>
    <datasource name='ds1' caption='Data'>
      <connection class='textscan' />
      <column name='[Sales]' datatype='real' role='measure' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Cluster View'>
      <table>
        <view>
          <datasource-dependencies datasource='ds1'>
            <column name='[Sales]' datatype='real' role='measure' />
            <column name='[AdhocCluster:1]' datatype='integer'
                    role='dimension' />
          </datasource-dependencies>
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>"""

        doc = parse_xml(xml, source_path="cluster.twb")
        inv = extract_inventory(doc)
        ws = inv.worksheets[0]

        assert "clustering" in ws.analytics_features

    def test_worksheet_without_analytics_has_empty_list(self):
        """Regular worksheets should have empty analytics_features."""
        from tableau_migrate.tableau_parser.parser import parse_xml
        from tableau_migrate.inventory.extractor import (
            extract_inventory,
        )

        xml = b"""\
<?xml version='1.0' encoding='utf-8' ?>
<workbook caption='Simple' version='21.2'>
  <datasources>
    <datasource name='ds1' caption='Data'>
      <connection class='textscan' />
      <column name='[Sales]' datatype='real' role='measure' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Simple'>
      <table>
        <view>
          <datasource-dependencies datasource='ds1'>
            <column name='[Sales]' datatype='real' role='measure' />
          </datasource-dependencies>
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>"""

        doc = parse_xml(xml, source_path="simple.twb")
        inv = extract_inventory(doc)
        ws = inv.worksheets[0]

        assert ws.analytics_features == []


# ---------------------------------------------------------------------------
# Decide phase: analytics features become UnsupportedFeatureEntry
# ---------------------------------------------------------------------------


class TestAnalyticsFeaturesInDecidePhase:
    """Analytics features from worksheets should appear as unsupported
    features in the decide phase output."""

    def test_forecast_produces_unsupported_entry(self):
        """A worksheet with forecast should produce an
        UnsupportedFeatureEntry in the decide phase."""
        from tableau_migrate.agent.phases import run_decide_phase

        state = {
            "semantic_model": {
                "views": [{
                    "name": "data",
                    "fields": [{
                        "name": "sales",
                        "original_name": "Sales",
                        "lookml_type": "measure",
                        "confidence": 1.0,
                        "datatype": "real",
                    }],
                }],
            },
            "mode": "auto",
            "config": {},
            "raw_inventory": {
                "worksheets": [{
                    "name": "Trend Forecast",
                    "datasource_name": "ds1",
                    "used_fields": [],
                    "analytics_features": ["forecast"],
                }],
            },
        }

        result = run_decide_phase(state)
        unsupported = result.get("unsupported_features", [])

        forecast_entries = [
            e for e in unsupported
            if "forecast" in e.get("feature_type", "").lower()
            or "forecast" in e.get("reason", "").lower()
        ]
        assert len(forecast_entries) >= 1, (
            "Forecast analytics feature should produce an "
            "UnsupportedFeatureEntry"
        )

    def test_clustering_produces_unsupported_entry(self):
        """A worksheet with clustering should produce an
        UnsupportedFeatureEntry."""
        from tableau_migrate.agent.phases import run_decide_phase

        state = {
            "semantic_model": {
                "views": [{
                    "name": "data",
                    "fields": [{
                        "name": "sales",
                        "original_name": "Sales",
                        "lookml_type": "measure",
                        "confidence": 1.0,
                        "datatype": "real",
                    }],
                }],
            },
            "mode": "auto",
            "config": {},
            "raw_inventory": {
                "worksheets": [{
                    "name": "Cluster",
                    "datasource_name": "ds1",
                    "used_fields": [],
                    "analytics_features": ["clustering"],
                }],
            },
        }

        result = run_decide_phase(state)
        unsupported = result.get("unsupported_features", [])

        cluster_entries = [
            e for e in unsupported
            if "cluster" in e.get("feature_type", "").lower()
            or "cluster" in e.get("reason", "").lower()
        ]
        assert len(cluster_entries) >= 1, (
            "Clustering analytics feature should produce an "
            "UnsupportedFeatureEntry"
        )
