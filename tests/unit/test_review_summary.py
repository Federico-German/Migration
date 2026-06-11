"""Tests for build_review_summary and pipeline done event (tasks 3.1-3.3)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest


def _write_model(run_dir: Path, views: list) -> None:
    model = {"views": views}
    (run_dir / "normalized_semantic_model.json").write_text(json.dumps(model))


@pytest.mark.unit
class TestBuildReviewSummary:
    def test_counts_total_and_review_fields(self, tmp_path):
        from tableau_migrate.review.summary import build_review_summary

        _write_model(tmp_path, [
            {
                "name": "orders",
                "fields": [
                    {"name": "profit_ratio", "lookml_type": "measure", "confidence": 0.5, "needs_human_review": True, "formula": "SUM([Profit])/SUM([Sales])"},
                    {"name": "order_id", "lookml_type": "dimension", "confidence": 0.95, "needs_human_review": False, "formula": ""},
                    {"name": "region", "lookml_type": "dimension", "confidence": 0.9, "needs_human_review": False, "formula": ""},
                ],
            }
        ])

        summary = build_review_summary(tmp_path)

        assert summary["total_fields"] == 3
        assert summary["auto_translated"] == 2
        assert summary["needs_review"] == 1
        assert len(summary["review_fields"]) == 1
        assert summary["review_fields"][0]["field"] == "orders.profit_ratio"

    def test_no_flagged_fields_returns_zero(self, tmp_path):
        from tableau_migrate.review.summary import build_review_summary

        _write_model(tmp_path, [
            {
                "name": "orders",
                "fields": [
                    {"name": "order_id", "lookml_type": "dimension", "confidence": 0.95, "needs_human_review": False},
                ],
            }
        ])

        summary = build_review_summary(tmp_path)
        assert summary["needs_review"] == 0
        assert summary["review_fields"] == []

    def test_review_field_entry_contains_expected_keys(self, tmp_path):
        from tableau_migrate.review.summary import build_review_summary

        _write_model(tmp_path, [
            {
                "name": "v",
                "fields": [
                    {
                        "name": "x",
                        "lookml_type": "measure",
                        "confidence": 0.4,
                        "needs_human_review": True,
                        "formula": "[X]",
                        "migration_risk": "high",
                        "reasoning": "unclear",
                    }
                ],
            }
        ])

        summary = build_review_summary(tmp_path)
        rf = summary["review_fields"][0]
        assert rf["field"] == "v.x"
        assert "confidence" in rf
        assert "lookml_type" in rf
        assert "formula" in rf

    def test_missing_model_file_returns_empty_summary(self, tmp_path):
        from tableau_migrate.review.summary import build_review_summary

        summary = build_review_summary(tmp_path)
        assert summary["total_fields"] == 0
        assert summary["needs_review"] == 0

    def test_multiple_views(self, tmp_path):
        from tableau_migrate.review.summary import build_review_summary

        _write_model(tmp_path, [
            {"name": "v1", "fields": [
                {"name": "a", "lookml_type": "dimension", "confidence": 0.3, "needs_human_review": True, "formula": ""},
                {"name": "b", "lookml_type": "dimension", "confidence": 0.9, "needs_human_review": False, "formula": ""},
            ]},
            {"name": "v2", "fields": [
                {"name": "c", "lookml_type": "measure", "confidence": 0.4, "needs_human_review": True, "formula": ""},
            ]},
        ])

        summary = build_review_summary(tmp_path)
        assert summary["total_fields"] == 3
        assert summary["needs_review"] == 2
        fields = {rf["field"] for rf in summary["review_fields"]}
        assert fields == {"v1.a", "v2.c"}


@pytest.mark.unit
class TestPipelineDoneEventReviewSummary:
    def test_done_event_includes_review_summary_when_flagged(self, tmp_path):
        """The done event written to events.jsonl should include review_summary
        when there are fields needing human review."""
        events_path = tmp_path / "events.jsonl"
        _write_model(tmp_path, [
            {"name": "v", "fields": [
                {"name": "x", "lookml_type": "measure", "confidence": 0.4, "needs_human_review": True, "formula": ""},
            ]}
        ])

        from tableau_migrate.review.summary import build_review_summary
        from tableau_migrate.pipeline import _write_event

        summary = build_review_summary(tmp_path)
        _write_event(events_path, {"type": "done", "review_summary": summary})

        events = [json.loads(line) for line in events_path.read_text().splitlines()]
        done_event = next(e for e in events if e["type"] == "done")
        assert "review_summary" in done_event
        assert done_event["review_summary"]["needs_review"] == 1
