"""Unit tests for loading .tds and .tdsx Tableau data source files."""
from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from tableau_migrate.ingestion.errors import (
    MissingDatasourceError,
    UnsupportedFileTypeError,
)
from tableau_migrate.ingestion.loader import load_datasource
from tableau_migrate.tableau_parser.document import TableauDocument


_MINIMAL_TDS = b"""<?xml version='1.0' encoding='utf-8' ?>
<datasource name='Sales' caption='Sales Data' version='18.1'>
  <connection class='snowflake' dbname='ANALYTICS' server='acme.snowflakecomputing.com'>
    <relation name='Orders' table='[dbo].[orders]' type='table' />
  </connection>
  <column caption='Revenue' datatype='real' name='[Revenue]' role='measure' />
  <column caption='Category' datatype='string' name='[Category]' role='dimension' />
</datasource>
"""


def _write_tds(folder: Path, name: str = "data.tds") -> Path:
    p = folder / name
    p.write_bytes(_MINIMAL_TDS)
    return p


def _write_tdsx(folder: Path, name: str = "data.tdsx") -> Path:
    tds_path = folder / "inner.tds"
    tds_path.write_bytes(_MINIMAL_TDS)
    zip_path = folder / name
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.write(tds_path, arcname="inner.tds")
    tds_path.unlink()
    return zip_path


# ---------------------------------------------------------------------------
# load_datasource — happy paths
# ---------------------------------------------------------------------------


class TestLoadDatasourceTds:
    def test_parse_tds_returns_tableau_document(self, tmp_path: Path) -> None:
        tds = _write_tds(tmp_path)
        doc = load_datasource(tds)
        assert isinstance(doc, TableauDocument)

    def test_tds_root_tag_is_datasource(self, tmp_path: Path) -> None:
        tds = _write_tds(tmp_path)
        doc = load_datasource(tds)
        assert doc.root.tag == "datasource"

    def test_tds_source_path_is_set(self, tmp_path: Path) -> None:
        tds = _write_tds(tmp_path)
        doc = load_datasource(tds)
        assert "data.tds" in doc.source_path

    def test_accepts_string_path(self, tmp_path: Path) -> None:
        tds = _write_tds(tmp_path)
        doc = load_datasource(str(tds))
        assert doc.root.tag == "datasource"


class TestLoadDatasourceTdsx:
    def test_parse_tdsx_returns_tableau_document(self, tmp_path: Path) -> None:
        tdsx = _write_tdsx(tmp_path)
        doc = load_datasource(tdsx)
        assert isinstance(doc, TableauDocument)

    def test_tdsx_root_tag_is_datasource(self, tmp_path: Path) -> None:
        tdsx = _write_tdsx(tmp_path)
        doc = load_datasource(tdsx)
        assert doc.root.tag == "datasource"


# ---------------------------------------------------------------------------
# load_datasource — error paths
# ---------------------------------------------------------------------------


class TestLoadDatasourceErrors:
    def test_unsupported_extension_raises(self, tmp_path: Path) -> None:
        bad = tmp_path / "data.twb"
        bad.write_bytes(_MINIMAL_TDS)
        with pytest.raises(UnsupportedFileTypeError) as exc_info:
            load_datasource(bad)
        assert ".twb" in str(exc_info.value)

    def test_csv_extension_raises(self, tmp_path: Path) -> None:
        bad = tmp_path / "data.csv"
        bad.write_bytes(b"a,b,c")
        with pytest.raises(UnsupportedFileTypeError):
            load_datasource(bad)

    def test_tdsx_with_no_tds_inside_raises(self, tmp_path: Path) -> None:
        zip_path = tmp_path / "empty.tdsx"
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("readme.txt", "nothing here")
        with pytest.raises(MissingDatasourceError):
            load_datasource(zip_path)
