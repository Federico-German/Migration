"""Integration tests for FastAPI endpoints (task 12.1).

These tests start the FastAPI app in-process via TestClient against real
fixture files, but without invoking the LLM pipeline (background tasks
are not awaited — we verify the API surface, not migration results).
"""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

FIXTURE_DIR = Path(__file__).parent.parent / "fixtures"
SIMPLE_TWB = FIXTURE_DIR / "simple_workbook.twb"


@pytest.fixture()
def client(tmp_path):
    from tableau_migrate.api.server import create_app

    app = create_app(output_root=str(tmp_path))
    return TestClient(app), tmp_path


@pytest.mark.integration
def test_list_migrations_empty(client):
    c, _ = client
    resp = c.get("/api/migrations")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.integration
def test_upload_twb_returns_run_id(client):
    c, _ = client
    with open(SIMPLE_TWB, "rb") as f:
        resp = c.post(
            "/api/migrations",
            files={"file": ("simple_workbook.twb", f, "application/xml")},
        )
    assert resp.status_code == 201
    body = resp.json()
    assert "id" in body
    assert body["status"] == "running"


@pytest.mark.integration
def test_upload_invalid_extension_rejected(client):
    c, _ = client
    resp = c.post(
        "/api/migrations",
        files={"file": ("data.csv", b"col1,col2\n1,2", "text/csv")},
    )
    assert resp.status_code == 422


@pytest.mark.integration
def test_list_migrations_shows_uploaded_run(client):
    c, _ = client
    with open(SIMPLE_TWB, "rb") as f:
        upload = c.post(
            "/api/migrations",
            files={"file": ("simple_workbook.twb", f, "application/xml")},
        )
    run_id = upload.json()["id"]

    resp = c.get("/api/migrations")
    ids = [r["id"] for r in resp.json()]
    assert run_id in ids


@pytest.mark.integration
def test_artifact_endpoints_return_404_before_pipeline(client, monkeypatch):
    # TestClient runs BackgroundTasks synchronously, so the pipeline would
    # complete before we can check 404s.  Patch the background coroutine to
    # a no-op so no artifacts are ever written.
    import tableau_migrate.api.routes.migrations as migrations_mod

    async def _noop(*args, **kwargs):
        pass

    monkeypatch.setattr(
        migrations_mod, "_start_migration_background", _noop
    )

    c, _ = client
    with open(SIMPLE_TWB, "rb") as f:
        upload = c.post(
            "/api/migrations",
            files={"file": ("simple_workbook.twb", f, "application/xml")},
        )
    run_id = upload.json()["id"]

    for path in ("graph", "model", "lookml", "reports", "reasoning"):
        resp = c.get(f"/api/migrations/{run_id}/{path}")
        assert resp.status_code == 404, (
            f"Expected 404 for /{path} before pipeline, got {resp.status_code}"
        )


@pytest.mark.integration
def test_artifact_endpoints_serve_files_when_present(client):
    c, tmp_path = client
    with open(SIMPLE_TWB, "rb") as f:
        upload = c.post(
            "/api/migrations",
            files={"file": ("simple_workbook.twb", f, "application/xml")},
        )
    run_id = upload.json()["id"]
    run_dir = tmp_path / run_id

    graph_data = {"nodes": [], "edges": []}
    (run_dir / "semantic_graph.json").write_text(json.dumps(graph_data))

    model_data = {"views": []}
    (run_dir / "normalized_semantic_model.json").write_text(
        json.dumps(model_data)
    )

    lookml_dir = run_dir / "lookml"
    lookml_dir.mkdir(exist_ok=True)
    (lookml_dir / "test.view.lkml").write_text("view: test {}")

    reports_dir = run_dir / "reports"
    reports_dir.mkdir(exist_ok=True)
    (reports_dir / "migration_report.md").write_text("# Report")

    (run_dir / "reasoning_log.json").write_text(json.dumps([{"field": "x"}]))

    assert c.get(f"/api/migrations/{run_id}/graph").status_code == 200
    assert c.get(f"/api/migrations/{run_id}/model").status_code == 200
    lookml_resp = c.get(f"/api/migrations/{run_id}/lookml")
    assert lookml_resp.status_code == 200
    assert "lookml/test.view.lkml" in lookml_resp.json()
    assert c.get(f"/api/migrations/{run_id}/reports").status_code == 200
    assert c.get(f"/api/migrations/{run_id}/reasoning").status_code == 200


@pytest.mark.integration
def test_field_update_round_trip(client):
    c, tmp_path = client
    with open(SIMPLE_TWB, "rb") as f:
        upload = c.post(
            "/api/migrations",
            files={"file": ("simple_workbook.twb", f, "application/xml")},
        )
    run_id = upload.json()["id"]
    run_dir = tmp_path / run_id

    model = {
        "views": [
            {
                "name": "orders",
                "fields": [
                    {"name": "profit_ratio", "lookml_type": "dimension"}
                ],
            }
        ]
    }
    (run_dir / "normalized_semantic_model.json").write_text(
        json.dumps(model)
    )

    resp = c.put(
        f"/api/migrations/{run_id}/fields/profit_ratio",
        json={"lookml_type": "measure"},
    )
    assert resp.status_code == 200
    assert resp.json()["lookml_type"] == "measure"

    updated = json.loads(
        (run_dir / "normalized_semantic_model.json").read_text()
    )
    field = updated["views"][0]["fields"][0]
    assert field["lookml_type"] == "measure"


@pytest.mark.integration
def test_decision_endpoint_stores_and_accumulates(client):
    c, tmp_path = client
    with open(SIMPLE_TWB, "rb") as f:
        upload = c.post(
            "/api/migrations",
            files={"file": ("simple_workbook.twb", f, "application/xml")},
        )
    run_id = upload.json()["id"]

    for decision in ["measure", "dimension"]:
        resp = c.post(
            f"/api/migrations/{run_id}/decisions",
            json={
                "field": f"field_{decision}",
                "decision": decision,
                "reason": "test",
            },
        )
        assert resp.status_code == 200

    run_dir = tmp_path / run_id
    stored = json.loads((run_dir / "human_decisions.json").read_text())
    assert len(stored) == 2
    assert stored[0]["decision"] == "measure"
    assert stored[1]["decision"] == "dimension"


@pytest.mark.integration
def test_unknown_run_id_returns_404(client):
    c, _ = client
    assert c.get("/api/migrations/nonexistent/graph").status_code == 404
    assert c.get("/api/migrations/nonexistent/model").status_code == 404
    assert (
        c.put(
            "/api/migrations/nonexistent/fields/f",
            json={"lookml_type": "dimension"},
        ).status_code
        == 404
    )
    assert (
        c.post(
            "/api/migrations/nonexistent/decisions",
            json={"field": "f", "decision": "measure", "reason": ""},
        ).status_code
        == 404
    )
