"""Unit tests for folder-based input in run_ingest_phase()."""
from __future__ import annotations

from pathlib import Path

from tableau_migrate.agent.phases import run_ingest_phase
from tableau_migrate.semantic.models import NormalizedSemanticLayer


_MINIMAL_TWB = b"""<?xml version='1.0' encoding='utf-8' ?>
<workbook source-build='2023.1.0' source-platform='mac'>
  <datasources>
    <datasource name='federated.xyz' caption='Sales Data'>
      <connection class='snowflake' dbname='DB' server='srv'>
        <relation name='Orders' table='[dbo].[orders]' type='table'/>
      </connection>
      <column caption='Revenue' datatype='real' name='[Revenue]' role='measure'/>
    </datasource>
  </datasources>
  <worksheets/>
  <dashboards/>
</workbook>
"""

_MINIMAL_TDS = b"""<?xml version='1.0' encoding='utf-8' ?>
<datasource name='Sales Data' caption='Sales Data' version='18.1'>
  <connection class='snowflake' dbname='DB' server='srv'>
    <relation name='Orders' table='[dbo].[orders]' type='table'/>
  </connection>
  <column caption='Revenue' datatype='real' name='[Revenue]' role='measure'/>
  <column caption='Category' datatype='string' name='[Category]' role='dimension'/>
  <column caption='Profit' datatype='real' name='[Profit]' role='measure'/>
</datasource>
"""


def _write_folder_both(folder: Path) -> Path:
    (folder / "report.twb").write_bytes(_MINIMAL_TWB)
    (folder / "data.tds").write_bytes(_MINIMAL_TDS)
    return folder


def _write_folder_twb_only(folder: Path) -> Path:
    (folder / "report.twb").write_bytes(_MINIMAL_TWB)
    return folder


def _write_folder_tds_only(folder: Path) -> Path:
    (folder / "data.tds").write_bytes(_MINIMAL_TDS)
    return folder


def _parse_normalized(state_result: dict) -> NormalizedSemanticLayer:
    json_str = state_result["normalized_model"]
    assert json_str, "normalized_model is empty"
    return NormalizedSemanticLayer.model_validate_json(json_str)


# ---------------------------------------------------------------------------
# Folder with both TWB + TDS
# ---------------------------------------------------------------------------


class TestIngestPhaseFolderCombined:
    def test_combined_folder_produces_combined_source_type(
        self, tmp_path: Path
    ) -> None:
        _write_folder_both(tmp_path)
        result = run_ingest_phase({"input_path": str(tmp_path)})
        normalized = _parse_normalized(result)
        assert normalized.source_type == "combined"

    def test_combined_folder_no_error(self, tmp_path: Path) -> None:
        _write_folder_both(tmp_path)
        result = run_ingest_phase({"input_path": str(tmp_path)})
        assert not result.get("raw_inventory", {}).get("error")

    def test_combined_folder_has_enriched_fields(
        self, tmp_path: Path
    ) -> None:
        _write_folder_both(tmp_path)
        result = run_ingest_phase({"input_path": str(tmp_path)})
        normalized = _parse_normalized(result)
        ds = normalized.datasources[0]
        field_names = [f.name for f in ds.fields]
        assert "category" in field_names or "profit" in field_names


# ---------------------------------------------------------------------------
# Folder with TWB only
# ---------------------------------------------------------------------------


class TestIngestPhaseFolderTwbOnly:
    def test_twb_only_produces_workbook_source_type(
        self, tmp_path: Path
    ) -> None:
        _write_folder_twb_only(tmp_path)
        result = run_ingest_phase({"input_path": str(tmp_path)})
        normalized = _parse_normalized(result)
        assert normalized.source_type == "workbook"

    def test_twb_only_emits_warning_in_inventory(
        self, tmp_path: Path
    ) -> None:
        _write_folder_twb_only(tmp_path)
        result = run_ingest_phase({"input_path": str(tmp_path)})
        raw = result.get("raw_inventory", {})
        warnings = raw.get("warnings", [])
        assert any(".tds" in w.lower() or "data source" in w.lower()
                   for w in warnings)


# ---------------------------------------------------------------------------
# Folder with TDS only
# ---------------------------------------------------------------------------


class TestIngestPhaseFolderTdsOnly:
    def test_tds_only_produces_datasource_source_type(
        self, tmp_path: Path
    ) -> None:
        _write_folder_tds_only(tmp_path)
        result = run_ingest_phase({"input_path": str(tmp_path)})
        normalized = _parse_normalized(result)
        assert normalized.source_type == "datasource"

    def test_tds_only_emits_warning_in_inventory(
        self, tmp_path: Path
    ) -> None:
        _write_folder_tds_only(tmp_path)
        result = run_ingest_phase({"input_path": str(tmp_path)})
        raw = result.get("raw_inventory", {})
        warnings = raw.get("warnings", [])
        assert any(".twb" in w.lower() or "workbook" in w.lower()
                   for w in warnings)


# ---------------------------------------------------------------------------
# Single file path — backward compat
# ---------------------------------------------------------------------------


class TestIngestPhaseBackwardCompat:
    def test_single_twb_file_produces_workbook_source_type(
        self, tmp_path: Path
    ) -> None:
        twb = tmp_path / "report.twb"
        twb.write_bytes(_MINIMAL_TWB)
        result = run_ingest_phase({"input_path": str(twb)})
        normalized = _parse_normalized(result)
        assert normalized.source_type == "workbook"

    def test_single_twb_file_no_error(self, tmp_path: Path) -> None:
        twb = tmp_path / "report.twb"
        twb.write_bytes(_MINIMAL_TWB)
        result = run_ingest_phase({"input_path": str(twb)})
        assert not result.get("raw_inventory", {}).get("error")
