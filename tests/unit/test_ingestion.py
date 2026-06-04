"""RED tests for ingestion and Tableau parsing (tasks 3.1-3.7)."""

import io
import zipfile
import pytest
from pathlib import Path


@pytest.mark.unit
def test_twb_file_returns_parsed_document(simple_workbook_path):
    """3.1 A valid .twb path returns a parsed document object."""
    from tableau_migrate.ingestion.loader import load_workbook

    doc = load_workbook(simple_workbook_path)

    assert doc is not None
    assert doc.root is not None  # Should expose the parsed XML root


@pytest.mark.unit
def test_twbx_file_extracts_and_returns_parsed_document(simple_packaged_workbook_path):
    """3.2 A valid .twbx path extracts the archive and returns a parsed document object."""
    from tableau_migrate.ingestion.loader import load_workbook

    doc = load_workbook(simple_packaged_workbook_path)

    assert doc is not None
    assert doc.root is not None


@pytest.mark.unit
def test_unsupported_extension_returns_error(tmp_path):
    """3.3 An unsupported file extension returns UnsupportedFileTypeError."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.ingestion.errors import UnsupportedFileTypeError

    bad_file = tmp_path / "workbook.xlsx"
    bad_file.write_text("not a tableau file")

    with pytest.raises(UnsupportedFileTypeError) as exc_info:
        load_workbook(bad_file)

    assert ".xlsx" in str(exc_info.value)


@pytest.mark.unit
def test_malformed_xml_returns_parse_error(tmp_path):
    """3.4 Malformed XML returns TableauParseError without raising."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.ingestion.errors import TableauParseError

    bad_twb = tmp_path / "bad.twb"
    bad_twb.write_text("this is not xml at all <<<>>>")

    with pytest.raises(TableauParseError):
        load_workbook(bad_twb)


@pytest.mark.unit
def test_twbx_without_twb_inside_returns_error(tmp_path):
    """3.5 A .twbx archive without a .twb inside returns MissingWorkbookError."""
    from tableau_migrate.ingestion.loader import load_workbook
    from tableau_migrate.ingestion.errors import MissingWorkbookError

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("some_data.csv", "col1,col2\n1,2\n")
    buf.seek(0)

    bad_twbx = tmp_path / "empty.twbx"
    bad_twbx.write_bytes(buf.read())

    with pytest.raises(MissingWorkbookError):
        load_workbook(bad_twbx)


@pytest.mark.unit
def test_same_fixture_parsed_twice_produces_equal_documents(simple_workbook_path):
    """3.6 Two parses of the same fixture produce structurally equal documents."""
    from tableau_migrate.ingestion.loader import load_workbook

    doc1 = load_workbook(simple_workbook_path)
    doc2 = load_workbook(simple_workbook_path)

    assert doc1 == doc2


@pytest.mark.unit
def test_ingestion_never_calls_openai(simple_workbook_path, openai_mock_that_fails, monkeypatch):
    """3.7 Ingestion never invokes the OpenAI mock."""
    import tableau_migrate.ingestion.loader as loader_module
    monkeypatch.setattr(loader_module, "_llm_provider", openai_mock_that_fails, raising=False)

    from tableau_migrate.ingestion.loader import load_workbook

    # Must not raise AssertionError from the mock
    doc = load_workbook(simple_workbook_path)
    assert doc is not None
