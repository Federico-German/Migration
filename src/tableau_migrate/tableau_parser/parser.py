"""Tableau XML parser: converts raw XML bytes/text into a TableauDocument."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from tableau_migrate.ingestion.errors import TableauParseError
from tableau_migrate.tableau_parser.document import TableauDocument


def parse_xml(content: bytes | str, source_path: str) -> TableauDocument:
    """Parse Tableau XML content into a TableauDocument.

    Args:
        content: Raw bytes or text of the .twb XML.
        source_path: String path used for traceability in the returned document.

    Returns:
        A TableauDocument with the parsed root element.

    Raises:
        TableauParseError: If the content is not valid XML.
    """
    try:
        if isinstance(content, str):
            root = ET.fromstring(content)
        else:
            root = ET.fromstring(content.decode("utf-8", errors="replace"))
    except ET.ParseError as exc:
        raise TableauParseError(f"Failed to parse Tableau XML from {source_path!r}: {exc}") from exc

    return TableauDocument(root=root, source_path=source_path)


def parse_file(path: Path) -> TableauDocument:
    """Parse a .twb file from disk.

    Args:
        path: Filesystem path to the .twb file.

    Returns:
        A TableauDocument with the parsed root element.

    Raises:
        TableauParseError: If the file content is not valid XML.
    """
    try:
        content = path.read_bytes()
    except OSError as exc:
        raise TableauParseError(f"Could not read file {path!r}: {exc}") from exc

    return parse_xml(content, source_path=str(path))
