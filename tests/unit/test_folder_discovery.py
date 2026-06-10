"""Unit tests for ingestion/discovery.py — folder-based Tableau file discovery."""
from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from tableau_migrate.ingestion.discovery import ScanResult, scan_input_folder
from tableau_migrate.ingestion.errors import NoTableauFilesError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_file(folder: Path, name: str) -> Path:
    p = folder / name
    p.write_text("<placeholder/>")
    return p


def _make_zip(folder: Path, zip_name: str, inner_name: str) -> Path:
    zip_path = folder / zip_name
    inner_path = folder / inner_name
    inner_path.write_text("<placeholder/>")
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.write(inner_path, arcname=inner_name)
    inner_path.unlink()
    return zip_path


# ---------------------------------------------------------------------------
# ScanResult dataclass
# ---------------------------------------------------------------------------


class TestScanResult:
    def test_fields_populated(self, tmp_path: Path) -> None:
        twb = tmp_path / "report.twbx"
        tds = tmp_path / "metrics.tdsx"
        result = ScanResult(twb_path=twb, tds_path=tds, warnings=[])
        assert result.twb_path == twb
        assert result.tds_path == tds
        assert result.warnings == []

    def test_twb_path_can_be_none(self) -> None:
        result = ScanResult(twb_path=None, tds_path=Path("x.tds"), warnings=["w"])
        assert result.twb_path is None

    def test_tds_path_can_be_none(self) -> None:
        result = ScanResult(twb_path=Path("x.twb"), tds_path=None, warnings=[])
        assert result.tds_path is None


# ---------------------------------------------------------------------------
# scan_input_folder — happy paths
# ---------------------------------------------------------------------------


class TestScanInputFolderBothFiles:
    def test_finds_twb_and_tds(self, tmp_path: Path) -> None:
        _make_file(tmp_path, "sales.twb")
        _make_file(tmp_path, "data.tds")
        result = scan_input_folder(tmp_path)
        assert result.twb_path is not None
        assert result.twb_path.name == "sales.twb"
        assert result.tds_path is not None
        assert result.tds_path.name == "data.tds"
        assert result.warnings == []

    def test_finds_twbx_and_tdsx(self, tmp_path: Path) -> None:
        _make_file(tmp_path, "sales.twbx")
        _make_file(tmp_path, "data.tdsx")
        result = scan_input_folder(tmp_path)
        assert result.twb_path.suffix.lower() == ".twbx"
        assert result.tds_path.suffix.lower() == ".tdsx"
        assert result.warnings == []

    def test_returns_no_warnings_when_both_present(self, tmp_path: Path) -> None:
        _make_file(tmp_path, "a.twb")
        _make_file(tmp_path, "b.tds")
        result = scan_input_folder(tmp_path)
        assert result.warnings == []


class TestScanInputFolderTwbOnly:
    def test_twb_only_sets_tds_path_to_none(self, tmp_path: Path) -> None:
        _make_file(tmp_path, "report.twb")
        result = scan_input_folder(tmp_path)
        assert result.twb_path is not None
        assert result.tds_path is None

    def test_twb_only_emits_warning(self, tmp_path: Path) -> None:
        _make_file(tmp_path, "report.twb")
        result = scan_input_folder(tmp_path)
        assert len(result.warnings) == 1
        assert ".tds" in result.warnings[0].lower() or "data source" in result.warnings[0].lower()


class TestScanInputFolderTdsOnly:
    def test_tds_only_sets_twb_path_to_none(self, tmp_path: Path) -> None:
        _make_file(tmp_path, "data.tds")
        result = scan_input_folder(tmp_path)
        assert result.twb_path is None
        assert result.tds_path is not None

    def test_tds_only_emits_warning(self, tmp_path: Path) -> None:
        _make_file(tmp_path, "data.tds")
        result = scan_input_folder(tmp_path)
        assert len(result.warnings) == 1
        assert ".twb" in result.warnings[0].lower() or "workbook" in result.warnings[0].lower()


# ---------------------------------------------------------------------------
# scan_input_folder — empty / no Tableau files
# ---------------------------------------------------------------------------


class TestScanInputFolderEmpty:
    def test_empty_folder_raises(self, tmp_path: Path) -> None:
        with pytest.raises(NoTableauFilesError):
            scan_input_folder(tmp_path)

    def test_folder_with_unrelated_files_raises(self, tmp_path: Path) -> None:
        _make_file(tmp_path, "notes.txt")
        _make_file(tmp_path, "image.png")
        with pytest.raises(NoTableauFilesError):
            scan_input_folder(tmp_path)


# ---------------------------------------------------------------------------
# scan_input_folder — multiple files of same type
# ---------------------------------------------------------------------------


class TestScanInputFolderMultiple:
    def test_multiple_twbs_first_wins(self, tmp_path: Path) -> None:
        _make_file(tmp_path, "a.twb")
        _make_file(tmp_path, "b.twb")
        _make_file(tmp_path, "data.tds")
        result = scan_input_folder(tmp_path)
        assert result.twb_path is not None
        assert result.twb_path.suffix.lower() == ".twb"

    def test_multiple_twbs_emits_warning(self, tmp_path: Path) -> None:
        _make_file(tmp_path, "a.twb")
        _make_file(tmp_path, "b.twb")
        _make_file(tmp_path, "data.tds")
        result = scan_input_folder(tmp_path)
        warning_text = " ".join(result.warnings).lower()
        assert "multiple" in warning_text or "workbook" in warning_text

    def test_multiple_tds_emits_warning(self, tmp_path: Path) -> None:
        _make_file(tmp_path, "report.twb")
        _make_file(tmp_path, "a.tds")
        _make_file(tmp_path, "b.tds")
        result = scan_input_folder(tmp_path)
        warning_text = " ".join(result.warnings).lower()
        assert "multiple" in warning_text or "data source" in warning_text


# ---------------------------------------------------------------------------
# scan_input_folder — case-insensitive extension matching
# ---------------------------------------------------------------------------


class TestScanInputFolderCaseInsensitive:
    def test_uppercase_twb_extension(self, tmp_path: Path) -> None:
        (tmp_path / "Sales.TWB").write_text("<placeholder/>")
        _make_file(tmp_path, "data.tds")
        result = scan_input_folder(tmp_path)
        assert result.twb_path is not None

    def test_uppercase_tds_extension(self, tmp_path: Path) -> None:
        _make_file(tmp_path, "report.twb")
        (tmp_path / "Data.TDS").write_text("<placeholder/>")
        result = scan_input_folder(tmp_path)
        assert result.tds_path is not None

    def test_mixed_case_twbx(self, tmp_path: Path) -> None:
        (tmp_path / "Sales.TwBx").write_text("<placeholder/>")
        _make_file(tmp_path, "data.tdsx")
        result = scan_input_folder(tmp_path)
        assert result.twb_path is not None
