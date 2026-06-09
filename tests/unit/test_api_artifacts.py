"""Tests for artifact retrieval endpoints (tasks 3.1–3.10)."""
import json
import pytest
from fastapi.testclient import TestClient


def _make_client(tmp_path):
    from tableau_migrate.api.server import create_app

    app = create_app(output_root=str(tmp_path))
    return TestClient(app)


def _make_run(tmp_path, run_id="run-abc"):
    run_dir = tmp_path / run_id
    run_dir.mkdir()
    return run_dir


@pytest.mark.unit
def test_get_graph_returns_json(tmp_path):
    run_dir = _make_run(tmp_path)
    graph_data = {"nodes": [{"id": "n1"}], "edges": []}
    (run_dir / "semantic_graph.json").write_text(json.dumps(graph_data))

    client = _make_client(tmp_path)
    response = client.get("/api/migrations/run-abc/graph")
    assert response.status_code == 200
    assert response.json() == graph_data


@pytest.mark.unit
def test_get_graph_404_on_missing(tmp_path):
    client = _make_client(tmp_path)
    response = client.get("/api/migrations/run-zzz/graph")
    assert response.status_code == 404


@pytest.mark.unit
def test_get_model_returns_json(tmp_path):
    run_dir = _make_run(tmp_path)
    model_data = {"views": []}
    (run_dir / "normalized_semantic_model.json").write_text(
        json.dumps(model_data)
    )

    client = _make_client(tmp_path)
    response = client.get("/api/migrations/run-abc/model")
    assert response.status_code == 200
    assert response.json() == model_data


@pytest.mark.unit
def test_get_model_404_on_missing(tmp_path):
    client = _make_client(tmp_path)
    response = client.get("/api/migrations/run-zzz/model")
    assert response.status_code == 404


@pytest.mark.unit
def test_get_lookml_returns_file_map(tmp_path):
    run_dir = _make_run(tmp_path)
    lookml_dir = run_dir / "lookml" / "views"
    lookml_dir.mkdir(parents=True)
    (lookml_dir / "orders.view.lkml").write_text("view: orders {}")

    client = _make_client(tmp_path)
    response = client.get("/api/migrations/run-abc/lookml")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, dict)
    assert any("orders.view.lkml" in k for k in data)


@pytest.mark.unit
def test_get_lookml_404_on_missing(tmp_path):
    client = _make_client(tmp_path)
    response = client.get("/api/migrations/run-zzz/lookml")
    assert response.status_code == 404


@pytest.mark.unit
def test_get_reports_returns_file_map(tmp_path):
    run_dir = _make_run(tmp_path)
    reports_dir = run_dir / "reports"
    reports_dir.mkdir()
    (reports_dir / "decision_log.md").write_text("# Decision Log")

    client = _make_client(tmp_path)
    response = client.get("/api/migrations/run-abc/reports")
    assert response.status_code == 200
    data = response.json()
    assert "decision_log.md" in data
    assert data["decision_log.md"] == "# Decision Log"


@pytest.mark.unit
def test_get_reports_404_on_missing(tmp_path):
    client = _make_client(tmp_path)
    response = client.get("/api/migrations/run-zzz/reports")
    assert response.status_code == 404


@pytest.mark.unit
def test_get_reasoning_returns_array(tmp_path):
    run_dir = _make_run(tmp_path)
    # Write a proper ReasoningRecord-shaped entry.  The API normalizer derives
    # `field` from `decision` and `view` from `phase`, and stringifies
    # `reasoning_chain` — so assert the normalized output, not raw pass-through.
    raw_record = {
        "phase": "analyze",
        "decision": "profit",
        "confidence": 0.9,
        "reasoning_chain": ["step 1", "step 2"],
    }
    (run_dir / "reasoning_log.json").write_text(json.dumps([raw_record]))

    client = _make_client(tmp_path)
    response = client.get("/api/migrations/run-abc/reasoning")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["field"] == "profit"
    assert data[0]["view"] == "analyze"
    assert data[0]["confidence"] == 0.9
    assert data[0]["reasoning_chain"] == "step 1\nstep 2"


@pytest.mark.unit
def test_get_reasoning_404_on_missing(tmp_path):
    client = _make_client(tmp_path)
    response = client.get("/api/migrations/run-zzz/reasoning")
    assert response.status_code == 404
