"""Tests for review API routes (tasks 4.1-4.8)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


def _make_client(tmp_path):
    from tableau_migrate.api.server import create_app
    app = create_app(output_root=str(tmp_path))
    return TestClient(app)


def _make_run(tmp_path, run_id="run-abc", views=None):
    run_dir = tmp_path / run_id
    run_dir.mkdir()
    model = {"views": views or []}
    (run_dir / "normalized_semantic_model.json").write_text(json.dumps(model))
    return run_dir


def _default_views():
    return [
        {
            "name": "order_facts",
            "fields": [
                {
                    "name": "profit_ratio",
                    "original_name": "Profit Ratio",
                    "lookml_type": "measure",
                    "confidence": 0.5,
                    "needs_human_review": True,
                    "formula": "SUM([Profit])/SUM([Sales])",
                    "sql": "SUM(profit)/NULLIF(SUM(sales),0)",
                    "migration_risk": "high",
                    "reasoning": "ratio calc is ambiguous",
                },
                {
                    "name": "order_id",
                    "original_name": "Order ID",
                    "lookml_type": "dimension",
                    "confidence": 0.95,
                    "needs_human_review": False,
                    "formula": "",
                    "sql": "${TABLE}.order_id",
                    "migration_risk": "low",
                    "reasoning": "simple pk",
                },
            ],
        }
    ]


# ---------------------------------------------------------------------------
# 4.1 / 4.2 — review-summary
# ---------------------------------------------------------------------------

@pytest.mark.unit
class TestReviewSummaryRoute:
    def test_returns_200_with_summary(self, tmp_path):
        _make_run(tmp_path, views=_default_views())
        client = _make_client(tmp_path)

        resp = client.get("/api/migrations/run-abc/review-summary")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total_fields"] == 2
        assert body["needs_review"] == 1
        assert body["auto_translated"] == 1
        assert len(body["review_fields"]) == 1
        assert body["review_fields"][0]["field"] == "order_facts.profit_ratio"

    def test_returns_zero_when_no_flagged_fields(self, tmp_path):
        views = [{"name": "v", "fields": [
            {"name": "x", "lookml_type": "dimension", "confidence": 0.9, "needs_human_review": False},
        ]}]
        _make_run(tmp_path, views=views)
        client = _make_client(tmp_path)

        resp = client.get("/api/migrations/run-abc/review-summary")
        assert resp.status_code == 200
        assert resp.json()["needs_review"] == 0

    def test_returns_404_for_missing_run(self, tmp_path):
        client = _make_client(tmp_path)
        resp = client.get("/api/migrations/run-zzz/review-summary")
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# 4.3 / 4.4 — field context
# ---------------------------------------------------------------------------

@pytest.mark.unit
class TestFieldContextRoute:
    def test_returns_200_with_field_context(self, tmp_path):
        _make_run(tmp_path, views=_default_views())
        client = _make_client(tmp_path)

        resp = client.get("/api/migrations/run-abc/fields/order_facts.profit_ratio/context")
        assert resp.status_code == 200
        body = resp.json()
        assert body["name"] == "profit_ratio"
        assert body["view_name"] == "order_facts"
        assert body["confidence"] == 0.5
        assert body["needs_human_review"] is True
        assert "formula" in body
        assert "current_lookml" in body

    def test_returns_404_for_missing_field(self, tmp_path):
        _make_run(tmp_path, views=_default_views())
        client = _make_client(tmp_path)

        resp = client.get("/api/migrations/run-abc/fields/order_facts.nonexistent/context")
        assert resp.status_code == 404

    def test_returns_404_for_missing_run(self, tmp_path):
        client = _make_client(tmp_path)
        resp = client.get("/api/migrations/run-zzz/fields/v.f/context")
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# 4.5 / 4.6 — accept field
# ---------------------------------------------------------------------------

@pytest.mark.unit
class TestAcceptFieldRoute:
    def test_accept_stores_override(self, tmp_path):
        run_dir = _make_run(tmp_path, views=_default_views())
        client = _make_client(tmp_path)

        resp = client.put(
            "/api/migrations/run-abc/fields/order_facts.profit_ratio/accept",
            json={"lookml": "measure: profit_ratio { type: number sql: 1 ;; }"},
        )
        assert resp.status_code == 200
        assert (run_dir / "field_overrides.json").exists()
        data = json.loads((run_dir / "field_overrides.json").read_text())
        assert data[0]["field"] == "order_facts.profit_ratio"
        assert data[0]["lookml"] == "measure: profit_ratio { type: number sql: 1 ;; }"

    def test_accept_replaces_existing_override(self, tmp_path):
        run_dir = _make_run(tmp_path, views=_default_views())
        client = _make_client(tmp_path)

        client.put(
            "/api/migrations/run-abc/fields/order_facts.profit_ratio/accept",
            json={"lookml": "old lookml"},
        )
        client.put(
            "/api/migrations/run-abc/fields/order_facts.profit_ratio/accept",
            json={"lookml": "new lookml"},
        )
        data = json.loads((run_dir / "field_overrides.json").read_text())
        assert len(data) == 1
        assert data[0]["lookml"] == "new lookml"

    def test_accept_returns_404_for_missing_run(self, tmp_path):
        client = _make_client(tmp_path)
        resp = client.put(
            "/api/migrations/run-zzz/fields/v.f/accept",
            json={"lookml": "x"},
        )
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# 4.7 / 4.8 — apply-overrides
# ---------------------------------------------------------------------------

@pytest.mark.unit
class TestApplyOverridesRoute:
    def test_apply_returns_200_with_patched_files(self, tmp_path):
        run_dir = _make_run(tmp_path, views=_default_views())

        lkml_dir = run_dir / "lookml" / "views"
        lkml_dir.mkdir(parents=True)
        (lkml_dir / "order_facts.view.lkml").write_text(
            "view: order_facts {\n  measure: profit_ratio {\n    type: number\n    sql: old ;;\n  }\n}\n"
        )

        client = _make_client(tmp_path)
        client.put(
            "/api/migrations/run-abc/fields/order_facts.profit_ratio/accept",
            json={"lookml": "measure: profit_ratio {\n  type: number\n  sql: new ;;\n}"},
        )

        resp = client.post("/api/migrations/run-abc/apply-overrides")
        assert resp.status_code == 200
        body = resp.json()
        assert "patched_files" in body
        assert len(body["patched_files"]) == 1

        content = (lkml_dir / "order_facts.view.lkml").read_text()
        assert "new" in content

    def test_apply_no_overrides_returns_empty_list(self, tmp_path):
        _make_run(tmp_path, views=_default_views())
        client = _make_client(tmp_path)

        resp = client.post("/api/migrations/run-abc/apply-overrides")
        assert resp.status_code == 200
        assert resp.json()["patched_files"] == []

    def test_apply_returns_404_for_missing_run(self, tmp_path):
        client = _make_client(tmp_path)
        resp = client.post("/api/migrations/run-zzz/apply-overrides")
        assert resp.status_code == 404
