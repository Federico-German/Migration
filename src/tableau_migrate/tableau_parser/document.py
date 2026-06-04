"""Typed document object returned by the Tableau parser."""
from __future__ import annotations

from dataclasses import dataclass
from xml.etree.ElementTree import Element


@dataclass
class TableauDocument:
    """Represents a parsed Tableau workbook XML document.

    Attributes:
        root: The root XML element of the parsed workbook.
        source_path: String representation of the original file path (for traceability).
    """

    root: Element
    source_path: str

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, TableauDocument):
            return NotImplemented
        return self.source_path == other.source_path and _elements_equal(self.root, other.root)

    def __repr__(self) -> str:
        return f"TableauDocument(source_path={self.source_path!r}, tag={self.root.tag!r})"


def _elements_equal(e1: Element, e2: Element) -> bool:
    """Recursively compare two XML elements for structural equality."""
    if e1.tag != e2.tag:
        return False
    if (e1.text or "").strip() != (e2.text or "").strip():
        return False
    if (e1.tail or "").strip() != (e2.tail or "").strip():
        return False
    if e1.attrib != e2.attrib:
        return False
    if len(e1) != len(e2):
        return False
    return all(_elements_equal(c1, c2) for c1, c2 in zip(e1, e2))
