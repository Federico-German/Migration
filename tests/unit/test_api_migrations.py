"""Tests for /api/migrations endpoints (tasks 2.3–2.6)."""
import json
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch


def _make_client(tmp_path):
    from tableau_migrate.api.server import create_app

    app = create_app(output_root=str(tmp_path))
    return TestClient(app)


@pytest.mark.unit
def test_list_migrations_empty_root(tmp_path):
    client = _make_client(tmp_path)
    response = client.get("/api/migrations")
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.unit
def test_list_migrations_with_runs(tmp_path):
    run_a = tmp_path / "run-abc"
    run_a.mkdir()
    (run_a / "semantic_graph.json").write_text('{"nodes": []}')

    run_b = tmp_path / "run-def"
    run_b.mkdir()
    (run_b / "semantic_graph.json").write_text('{"nodes": []}')

    client = _make_client(tmp_path)
    response = client.get("/api/migrations")
    assert response.status_code == 200
    data = response.json()
    ids = [r["id"] for r in data]
    assert "run-abc" in ids
    assert "run-def" in ids
    for run in data:
        assert "id" in run
        assert "status" in run
        assert "created_at" in run


@pytest.mark.unit
def test_upload_valid_twb(tmp_path):
    client = _make_client(tmp_path)

    twb_content = b"<workbook/>"
    patch_target = (
        "tableau_migrate.api.routes.migrations"
        "._run_pipeline_background"
    )
    with patch(patch_target):
        response = client.post(
            "/api/migrations",
            files={"file": ("test.twb", twb_content, "application/xml")},
            data={"config": json.dumps({"mode": "auto", "target": "lookml"})},
        )

    assert response.status_code == 201
    body = response.json()
    assert "id" in body
    assert body["status"] == "running"


# ---------------------------------------------------------------------------
# 4.1  upload endpoint schedules run_pipeline (not _start_migration_background)
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_upload_delegates_to_run_pipeline(tmp_path):
    """4.1 upload_migration schedules run_pipeline as background task."""
    patch_target = "tableau_migrate.api.routes.migrations.run_pipeline"
    with patch(patch_target) as mock_rp:
        client = _make_client(tmp_path)
        response = client.post(
            "/api/migrations",
            files={"file": ("test.twb", b"<workbook/>", "application/xml")},
            data={"config": json.dumps({"mode": "auto"})},
        )

    assert response.status_code == 201
    # run_pipeline must have been scheduled (called or added as background)
    # The background task runs synchronously in TestClient
    mock_rp.assert_called_once()
    call_kwargs = mock_rp.call_args
    # input_path must point inside a run dir/input/ folder
    input_path = call_kwargs.kwargs.get("input_path") or (
        call_kwargs.args[0] if call_kwargs.args else None
    )
    assert input_path is not None
    assert "input" in str(input_path)


# ---------------------------------------------------------------------------
# 4.2  _start_migration_background and _write_event must not exist in module
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_no_start_migration_background_in_module():
    """4.2 _start_migration_background must not be defined in migrations module."""
    import tableau_migrate.api.routes.migrations as migrations_mod
    assert not hasattr(migrations_mod, "_start_migration_background"), (
        "_start_migration_background still present in migrations module"
    )


@pytest.mark.unit
def test_no_write_event_closure_in_module():
    """4.2 _write_event must not be defined in migrations module."""
    import tableau_migrate.api.routes.migrations as migrations_mod
    assert not hasattr(migrations_mod, "_write_event"), (
        "_write_event still present in migrations module"
    )


@pytest.mark.unit
def test_run_summary_workbook_name_from_twbx(tmp_path):
    """_run_summary returns workbook_name from input/*.twbx stem."""
    run_dir = tmp_path / "run-xyz"
    input_dir = run_dir / "input"
    input_dir.mkdir(parents=True)
    (input_dir / "Sales Dashboard.twbx").write_bytes(b"")
    (run_dir / ".complete").write_text("")

    from tableau_migrate.api.routes.migrations import _run_summary

    summary = _run_summary(run_dir)
    assert summary["workbook_name"] == "Sales Dashboard"


@pytest.mark.unit
def test_run_summary_workbook_name_from_twb(tmp_path):
    """_run_summary returns workbook_name from input/*.twb stem."""
    run_dir = tmp_path / "run-twb"
    input_dir = run_dir / "input"
    input_dir.mkdir(parents=True)
    (input_dir / "HR Attrition.twb").write_bytes(b"")
    (run_dir / ".complete").write_text("")

    from tableau_migrate.api.routes.migrations import _run_summary

    summary = _run_summary(run_dir)
    assert summary["workbook_name"] == "HR Attrition"


@pytest.mark.unit
def test_run_summary_workbook_name_null_when_no_workbook(tmp_path):
    """_run_summary returns workbook_name=None when only datasource file present."""
    run_dir = tmp_path / "run-tds"
    input_dir = run_dir / "input"
    input_dir.mkdir(parents=True)
    (input_dir / "my_source.tds").write_bytes(b"")
    (run_dir / ".complete").write_text("")

    from tableau_migrate.api.routes.migrations import _run_summary

    summary = _run_summary(run_dir)
    assert summary["workbook_name"] is None


@pytest.mark.unit
def test_run_summary_workbook_name_null_when_input_missing(tmp_path):
    """_run_summary returns workbook_name=None when input/ directory is absent."""
    run_dir = tmp_path / "run-noinput"
    run_dir.mkdir()
    (run_dir / ".running").write_text("")

    from tableau_migrate.api.routes.migrations import _run_summary

    summary = _run_summary(run_dir)
    assert summary["workbook_name"] is None


@pytest.mark.unit
def test_run_summary_workbook_name_available_while_running(tmp_path):
    """_run_summary includes workbook_name even when pipeline is still running."""
    run_dir = tmp_path / "run-running"
    input_dir = run_dir / "input"
    input_dir.mkdir(parents=True)
    (input_dir / "Live Report.twbx").write_bytes(b"")
    (run_dir / ".running").write_text("")

    from tableau_migrate.api.routes.migrations import _run_summary

    summary = _run_summary(run_dir)
    assert summary["workbook_name"] == "Live Report"
    assert summary["status"] == "running"


@pytest.mark.unit
def test_upload_invalid_file_type(tmp_path):
    client = _make_client(tmp_path)
    response = client.post(
        "/api/migrations",
        files={"file": ("report.pdf", b"%PDF", "application/pdf")},
        data={"config": json.dumps({"mode": "auto", "target": "lookml"})},
    )
    assert response.status_code == 422
