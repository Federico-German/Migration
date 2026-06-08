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
        "._start_migration_background"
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


@pytest.mark.unit
def test_upload_invalid_file_type(tmp_path):
    client = _make_client(tmp_path)
    response = client.post(
        "/api/migrations",
        files={"file": ("report.pdf", b"%PDF", "application/pdf")},
        data={"config": json.dumps({"mode": "auto", "target": "lookml"})},
    )
    assert response.status_code == 422
