"""Tests for PUT /api/migrations/{id}/fields/{field_name} (task 4.1)."""
import json
import pytest
from fastapi.testclient import TestClient


def _make_client(tmp_path):
    from tableau_migrate.api.server import create_app

    app = create_app(output_root=str(tmp_path))
    return TestClient(app)


def _make_run_with_model(tmp_path, run_id="run-abc"):
    run_dir = tmp_path / run_id
    run_dir.mkdir()
    model = {
        "views": [
            {
                "name": "orders",
                "fields": [
                    {
                        "name": "profit_ratio",
                        "lookml_type": "measure",
                        "confidence": 0.9,
                    }
                ],
            }
        ]
    }
    (run_dir / "normalized_semantic_model.json").write_text(
        json.dumps(model)
    )
    return run_dir


@pytest.mark.unit
def test_update_field_lookml_type(tmp_path):
    _make_run_with_model(tmp_path)
    client = _make_client(tmp_path)

    response = client.put(
        "/api/migrations/run-abc/fields/profit_ratio",
        json={"lookml_type": "dimension"},
    )
    assert response.status_code == 200

    run_dir = tmp_path / "run-abc"
    updated = json.loads(
        (run_dir / "normalized_semantic_model.json").read_text()
    )
    field = updated["views"][0]["fields"][0]
    assert field["lookml_type"] == "dimension"


@pytest.mark.unit
def test_update_field_returns_updated_field(tmp_path):
    _make_run_with_model(tmp_path)
    client = _make_client(tmp_path)

    response = client.put(
        "/api/migrations/run-abc/fields/profit_ratio",
        json={"lookml_type": "dimension"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["lookml_type"] == "dimension"


@pytest.mark.unit
def test_update_nonexistent_field_returns_404(tmp_path):
    _make_run_with_model(tmp_path)
    client = _make_client(tmp_path)

    response = client.put(
        "/api/migrations/run-abc/fields/nonexistent_field",
        json={"lookml_type": "dimension"},
    )
    assert response.status_code == 404


@pytest.mark.unit
def test_update_field_missing_run_returns_404(tmp_path):
    client = _make_client(tmp_path)

    response = client.put(
        "/api/migrations/run-zzz/fields/profit_ratio",
        json={"lookml_type": "dimension"},
    )
    assert response.status_code == 404
