"""Loader: resolves .twb / .twbx paths and delegates to the XML parser."""
from __future__ import annotations

import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from tableau_migrate.ingestion.errors import (
    MissingDatasourceError,
    MissingWorkbookError,
    UnsupportedFileTypeError,
)
from tableau_migrate.tableau_parser.document import TableauDocument
from tableau_migrate.tableau_parser.parser import parse_file


_SUPPORTED_EXTENSIONS = {".twb", ".twbx"}
_DATASOURCE_EXTENSIONS = {".tds", ".tdsx"}


def load_workbook(path: Path | str) -> TableauDocument:
    """Load and parse a Tableau workbook file (.twb or .twbx).

    Args:
        path: Filesystem path to a .twb or .twbx file.

    Returns:
        A TableauDocument representing the parsed workbook XML.

    Raises:
        UnsupportedFileTypeError: If the extension is not .twb or .twbx.
        MissingWorkbookError: If a .twbx archive contains no .twb file.
        TableauParseError: If the .twb XML is malformed.
    """
    path = Path(path)
    suffix = path.suffix.lower()

    if suffix not in _SUPPORTED_EXTENSIONS:
        raise UnsupportedFileTypeError(suffix)

    if suffix == ".twb":
        return parse_file(path)

    # .twbx: extract the zip and locate the embedded .twb
    with _extracted_twb(path) as twb_path:
        return parse_file(twb_path)


@contextmanager
def _extracted_twb(twbx_path: Path) -> Generator[Path, None, None]:
    """Context manager that extracts a .twbx archive into a temp dir and yields
    the path to the inner .twb file, cleaning up on exit.

    Raises:
        MissingWorkbookError: If no .twb member is found inside the archive.
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        with zipfile.ZipFile(twbx_path, "r") as zf:
            twb_names = [n for n in zf.namelist(
            ) if n.lower().endswith(".twb")]
            if not twb_names:
                raise MissingWorkbookError()
            twb_name = twb_names[0]
            zf.extract(twb_name, path=tmp)
        yield tmp / twb_name


def load_datasource(path: Path | str) -> TableauDocument:
    """Load and parse a Tableau data source file (.tds or .tdsx).

    Args:
        path: Filesystem path to a .tds or .tdsx file.

    Returns:
        A TableauDocument representing the parsed datasource XML.

    Raises:
        UnsupportedFileTypeError: If the extension is not .tds or .tdsx.
        MissingDatasourceError: If a .tdsx archive contains no .tds file.
        TableauParseError: If the .tds XML is malformed.
    """
    path = Path(path)
    suffix = path.suffix.lower()

    if suffix not in _DATASOURCE_EXTENSIONS:
        raise UnsupportedFileTypeError(suffix)

    if suffix == ".tds":
        return parse_file(path)

    # .tdsx: extract the zip and locate the embedded .tds
    with _extracted_tds(path) as tds_path:
        return parse_file(tds_path)


@contextmanager
def _extracted_tds(tdsx_path: Path) -> Generator[Path, None, None]:
    """Context manager that extracts a .tdsx archive into a temp dir and yields
    the path to the inner .tds file, cleaning up on exit.

    Raises:
        MissingDatasourceError: If no .tds member is found inside the archive.
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        with zipfile.ZipFile(tdsx_path, "r") as zf:
            tds_names = [n for n in zf.namelist()
                         if n.lower().endswith(".tds")]
            if not tds_names:
                raise MissingDatasourceError()
            tds_name = tds_names[0]
            zf.extract(tds_name, path=tmp)
        yield tmp / tds_name
