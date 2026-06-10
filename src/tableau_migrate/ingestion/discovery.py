"""Folder-based discovery of Tableau input files."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from tableau_migrate.ingestion.errors import NoTableauFilesError


_TWB_EXTENSIONS = {".twb", ".twbx"}
_TDS_EXTENSIONS = {".tds", ".tdsx"}


@dataclass
class ScanResult:
    """Result of scanning a folder for Tableau files.

    Attributes:
        twb_path: Path to the discovered workbook file, or None.
        tds_path: Path to the discovered data source file, or None.
        warnings: List of non-fatal warning messages.
    """

    twb_path: Path | None
    tds_path: Path | None
    warnings: list[str] = field(default_factory=list)


def scan_input_folder(folder: Path | str) -> ScanResult:
    """Scan a folder for Tableau workbook and data source files.

    Discovers the first `.twb`/`.twbx` and first `.tds`/`.tdsx` file in the
    given folder (non-recursive, case-insensitive extension matching).

    Args:
        folder: Path to the directory to scan.

    Returns:
        A ScanResult with discovered paths and any warnings.

    Raises:
        NoTableauFilesError: If no Tableau files of any type are found.
    """
    folder = Path(folder)
    warnings: list[str] = []

    twb_files = sorted(
        p for p in folder.iterdir()
        if p.is_file() and p.suffix.lower() in _TWB_EXTENSIONS
    )
    tds_files = sorted(
        p for p in folder.iterdir()
        if p.is_file() and p.suffix.lower() in _TDS_EXTENSIONS
    )

    if not twb_files and not tds_files:
        raise NoTableauFilesError(str(folder))

    if not twb_files:
        warnings.append(
            "No workbook (.twb/.twbx) found in folder — "
            "proceeding with data source only."
        )
    elif len(twb_files) > 1:
        names = ", ".join(p.name for p in twb_files)
        warnings.append(
            f"Multiple workbook files found ({names}); "
            f"using {twb_files[0].name!r}."
        )

    if not tds_files:
        warnings.append(
            "No data source (.tds/.tdsx) found in folder — "
            "proceeding with workbook only."
        )
    elif len(tds_files) > 1:
        names = ", ".join(p.name for p in tds_files)
        warnings.append(
            f"Multiple data source files found ({names}); "
            f"using {tds_files[0].name!r}."
        )

    return ScanResult(
        twb_path=twb_files[0] if twb_files else None,
        tds_path=tds_files[0] if tds_files else None,
        warnings=warnings,
    )
