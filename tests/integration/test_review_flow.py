"""Integration test: full review flow — accept override → apply-overrides → verify .lkml patched."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


def _make_app(tmp_path):
    from tableau_migrate.api.server import create_app
    return create_app(output_root=str(tmp_path))


def _setup_run(tmp_path, run_id="run-review"):
    run_dir = tmp_path / run_id
    run_dir.mkdir()

    model = {
        "views": [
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
                        "reasoning": "ratio calculation requires care",
                    },
                    {
                        "name": "order_count",
                        "original_name": "Order Count",
                        "lookml_type": "measure",
                        "confidence": 0.95,
                        "needs_human_review": False,
                        "formula": "COUNT([Order ID])",
                        "sql": "COUNT(${TABLE}.order_id)",
                        "migration_risk": "low",
                        "reasoning": "simple count",
                    },
                ],
            }
        ]
    }
    (run_dir / "normalized_semantic_model.json").write_text(json.dumps(model))

    lkml_dir = run_dir / "lookml" / "views"
    lkml_dir.mkdir(parents=True)
    (lkml_dir / "order_facts.view.lkml").write_text(
        "view: order_facts {\n"
        "  measure: profit_ratio {\n"
        "    type: number\n"
        "    sql: SUM(${profit}) / NULLIF(SUM(${sales}), 0) ;;\n"
        "  }\n\n"
        "  measure: order_count {\n"
        "    type: count\n"
        "    sql: ${TABLE}.order_id ;;\n"
        "  }\n"
        "}\n"
    )

    return run_dir


@pytest.mark.integration
def test_full_review_flow(tmp_path):
    run_dir = _setup_run(tmp_path)
    app = _make_app(tmp_path)
    client = TestClient(app)

    # 1. Fetch review summary
    resp = client.get("/api/migrations/run-review/review-summary")
    assert resp.status_code == 200
    summary = resp.json()
    assert summary["needs_review"] == 1
    assert summary["total_fields"] == 2
    assert summary["review_fields"][0]["field"] == "order_facts.profit_ratio"

    # 2. Fetch field context
    resp = client.get(
        "/api/migrations/run-review/fields/order_facts.profit_ratio/context"
    )
    assert resp.status_code == 200
    ctx = resp.json()
    assert ctx["name"] == "profit_ratio"
    assert ctx["needs_human_review"] is True
    assert "current_lookml" in ctx

    # 3. Accept an override with edited LookML
    new_lookml = (
        "measure: profit_ratio {\n"
        "  type: number\n"
        "  sql: SAFE_DIVIDE(SUM(${profit}), SUM(${sales})) ;;\n"
        "  value_format_name: percent_2\n"
        "}"
    )
    resp = client.put(
        "/api/migrations/run-review/fields/order_facts.profit_ratio/accept",
        json={"lookml": new_lookml},
    )
    assert resp.status_code == 200

    overrides_file = run_dir / "field_overrides.json"
    assert overrides_file.exists()
    overrides = json.loads(overrides_file.read_text())
    assert len(overrides) == 1
    assert overrides[0]["field"] == "order_facts.profit_ratio"
    assert "SAFE_DIVIDE" in overrides[0]["lookml"]

    # 4. Apply overrides — patches .lkml file
    resp = client.post("/api/migrations/run-review/apply-overrides")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["patched_files"]) == 1
    assert "order_facts.view.lkml" in body["patched_files"][0]

    patched = (run_dir / "lookml" / "views" / "order_facts.view.lkml").read_text()
    assert "SAFE_DIVIDE" in patched
    assert "value_format_name: percent_2" in patched

    # 5. Non-overridden field is unchanged
    assert "order_count" in patched
