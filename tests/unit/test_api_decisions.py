"""Tests for POST /api/migrations/{id}/decisions (task 6.1)."""
import pytest
from fastapi.testclient import TestClient


def _make_client(tmp_path):
    from tableau_migrate.api.server import create_app

    app = create_app(output_root=str(tmp_path))
    return TestClient(app)


def _make_run(tmp_path, run_id="run-abc"):
    run_dir = tmp_path / run_id
    run_dir.mkdir()
    (run_dir / ".running").touch()
    return run_dir


@pytest.mark.unit
def test_submit_decision_returns_200(tmp_path):
    _make_run(tmp_path)
    client = _make_client(tmp_path)

    response = client.post(
        "/api/migrations/run-abc/decisions",
        json={
            "field": "profit_ratio",
            "decision": "measure",
            "reason": "User confirmed",
        },
    )
    assert response.status_code == 200


@pytest.mark.unit
def test_submit_decision_stores_response(tmp_path):
    _make_run(tmp_path)
    client = _make_client(tmp_path)

    client.post(
        "/api/migrations/run-abc/decisions",
        json={
            "field": "profit_ratio",
            "decision": "measure",
            "reason": "User confirmed",
        },
    )

    run_dir = tmp_path / "run-abc"
    queue_file = run_dir / "human_decisions.json"
    assert queue_file.exists()

    import json
    decisions = json.loads(queue_file.read_text())
    assert len(decisions) == 1
    assert decisions[0]["field"] == "profit_ratio"


@pytest.mark.unit
def test_submit_decision_missing_run_returns_404(tmp_path):
    client = _make_client(tmp_path)

    response = client.post(
        "/api/migrations/run-zzz/decisions",
        json={"field": "f", "decision": "measure", "reason": ""},
    )
    assert response.status_code == 404
