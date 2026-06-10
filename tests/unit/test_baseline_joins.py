"""Tests for baseline and analyze-phase join_relationships wiring (TDD RED)."""
from __future__ import annotations

from typing import Any


def _make_normalized_datasource(
    name: str = "orders",
    fields: list | None = None,
    source_table: str | None = None,
):
    from tableau_migrate.semantic.models import NormalizedDatasource

    return NormalizedDatasource(
        id=f"ds_{name}",
        name=name,
        label=name.title(),
        source_table=source_table,
        fields=fields or [],
    )


def _make_join_rel(left: str, right: str):
    from tableau_migrate.semantic.models import NormalizedJoinRelationship

    return NormalizedJoinRelationship(
        left_view=left,
        right_view=right,
        join_type="left",
        relationship="many_to_one",
        sql_on=f"${{{left}.id}} = ${{{right}.{left}_id}}",
    )


class TestBuildDeterministicBaselineForSplitDs:
    """4.1 RED: build_deterministic_baseline works unchanged for split datasource."""

    def test_split_datasource_produces_valid_baseline(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = _make_normalized_datasource(
            "opportunities", source_table="Opportunity")
        result = build_deterministic_baseline(ds)
        assert "views" in result
        assert len(result["views"]) >= 1
        assert result["views"][0]["name"] == "opportunities"

    def test_split_datasource_baseline_has_relationships_key(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = _make_normalized_datasource("account", source_table="Account")
        result = build_deterministic_baseline(ds)
        assert "relationships" in result
        assert isinstance(result["relationships"], list)


class TestAnalyzePhaseJoinRelationshipsMerging:
    """4.3 RED: analyze phase merges NormalizedSemanticLayer.join_relationships."""

    def _make_normalized_semantic_layer(
        self,
        ds_names: list[str],
        join_rels: list,
    ):
        from tableau_migrate.semantic.models import NormalizedSemanticLayer

        datasources = [_make_normalized_datasource(n) for n in ds_names]
        return NormalizedSemanticLayer(
            id="layer_test",
            name="test_workbook",
            label="Test Workbook",
            datasources=datasources,
            join_relationships=join_rels,
        )

    def test_join_relationships_serialized_into_normalized_model(self):
        rel = _make_join_rel("opportunities", "account")
        layer = self._make_normalized_semantic_layer(
            ["opportunities", "account"], [rel]
        )
        dumped = layer.model_dump_json()
        restored = type(layer).model_validate_json(dumped)
        assert len(restored.join_relationships) == 1
        assert restored.join_relationships[0].left_view == "opportunities"
        assert restored.join_relationships[0].right_view == "account"

    def test_analyze_phase_merges_join_rels_into_all_relationships(self):
        from unittest.mock import MagicMock, patch
        from tableau_migrate.agent.phases import run_analyze_phase

        rel = _make_join_rel("opportunities", "account")
        layer = self._make_normalized_semantic_layer(
            ["opportunities", "account"], [rel]
        )

        state: dict[str, Any] = {
            "normalized_model": layer.model_dump_json(),
            "config": {},
        }

        with patch(
            "tableau_migrate.agent.phases._run_react_loop",
            return_value={
                "reasoning_texts": [],
                "iterations": 1,
                "token_usage": {
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                },
            },
        ), patch(
            "tableau_migrate.agent.phases._enrich_descriptions",
            return_value={},
        ), patch(
            "tableau_migrate.agent.phases.get_analyze_tools",
            return_value=[],
        ), patch(
            "tableau_migrate.agent.phases.build_chat_model",
            return_value=MagicMock(),
        ), patch(
            "tableau_migrate.agent.phases.get_system_prompt",
            return_value="",
        ):
            result = run_analyze_phase(state)

        sem_model = result["semantic_model"]
        relationships = sem_model.get("relationships", [])
        join_rel_entries = [
            r for r in relationships
            if r.get("left_view") == "opportunities"
            and r.get("right_view") == "account"
        ]
        assert len(join_rel_entries) >= 1, (
            f"join_relationship not merged. Got relationships: {relationships}"
        )

    def test_merged_join_rel_has_correct_fields(self):
        from unittest.mock import MagicMock, patch
        from tableau_migrate.agent.phases import run_analyze_phase

        rel = _make_join_rel("opportunities", "account")
        layer = self._make_normalized_semantic_layer(
            ["opportunities", "account"], [rel]
        )

        state: dict[str, Any] = {
            "normalized_model": layer.model_dump_json(),
            "config": {},
        }

        with patch(
            "tableau_migrate.agent.phases._run_react_loop",
            return_value={
                "reasoning_texts": [],
                "iterations": 1,
                "token_usage": {
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                },
            },
        ), patch(
            "tableau_migrate.agent.phases._enrich_descriptions",
            return_value={},
        ), patch(
            "tableau_migrate.agent.phases.get_analyze_tools",
            return_value=[],
        ), patch(
            "tableau_migrate.agent.phases.build_chat_model",
            return_value=MagicMock(),
        ), patch(
            "tableau_migrate.agent.phases.get_system_prompt",
            return_value="",
        ):
            result = run_analyze_phase(state)

        sem_model = result["semantic_model"]
        join_entry = next(
            (r for r in sem_model.get("relationships", [])
             if r.get("right_view") == "account"),
            None,
        )
        assert join_entry is not None
        assert join_entry["relationship"] == "many_to_one"
        assert "sql_on" in join_entry
