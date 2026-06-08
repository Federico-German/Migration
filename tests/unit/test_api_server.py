"""Tests for FastAPI application factory (task 2.1)."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.mark.unit
def test_create_app_returns_fastapi_instance(tmp_path):
    from tableau_migrate.api.server import create_app

    app = create_app(output_root=str(tmp_path))
    assert isinstance(app, FastAPI)


@pytest.mark.unit
def test_create_app_cors_allows_localhost(tmp_path):
    from tableau_migrate.api.server import create_app

    app = create_app(output_root=str(tmp_path))
    client = TestClient(app)
    response = client.options(
        "/api/migrations",
        headers={"Origin": "http://localhost:3000"},
    )
    assert response.headers.get("access-control-allow-origin") in (
        "http://localhost:3000",
        "*",
    )


@pytest.mark.unit
def test_create_app_stores_output_root(tmp_path):
    from tableau_migrate.api.server import create_app

    app = create_app(output_root=str(tmp_path))
    assert app.state.output_root == str(tmp_path)
