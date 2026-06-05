"""Tests for MigrationState TypedDict schema (Task 6)."""
import operator

from tableau_migrate.agent.state import MigrationState, reasoning_log_reducer


class TestMigrationStateFields:
    """Verify all required fields exist on MigrationState."""

    def test_input_fields_exist(self):
        annotations = MigrationState.__annotations__
        assert "input_path" in annotations
        assert "output_dir" in annotations
        assert "mode" in annotations
        assert "config" in annotations

    def test_ingestion_output_fields_exist(self):
        annotations = MigrationState.__annotations__
        assert "raw_inventory" in annotations

    def test_analyze_output_fields_exist(self):
        annotations = MigrationState.__annotations__
        assert "semantic_model" in annotations
        assert "reasoning_log" in annotations

    def test_generate_output_fields_exist(self):
        annotations = MigrationState.__annotations__
        assert "migration_plan" in annotations
        assert "generated_artifacts" in annotations

    def test_validate_output_fields_exist(self):
        annotations = MigrationState.__annotations__
        assert "validation_results" in annotations
        assert "needs_refinement" in annotations
        assert "refinement_feedback" in annotations
        assert "refinement_count" in annotations

    def test_hitl_fields_exist(self):
        annotations = MigrationState.__annotations__
        assert "pending_human_decisions" in annotations
        assert "human_responses" in annotations

    def test_messages_field_exists(self):
        annotations = MigrationState.__annotations__
        assert "messages" in annotations

    def test_normalized_model_field_exists(self):
        annotations = MigrationState.__annotations__
        assert "normalized_model" in annotations

    def test_semantic_graph_json_field_exists(self):
        annotations = MigrationState.__annotations__
        assert "semantic_graph_json" in annotations

    def test_normalized_model_accepts_string(self):
        state: MigrationState = {
            "input_path": "/path/to/workbook.twb",
            "output_dir": "/path/to/output",
            "mode": "auto",
            "config": {},
            "raw_inventory": {},
            "normalized_model": '{"datasources": []}',
            "semantic_graph_json": '{"nodes": [], "edges": []}',
            "semantic_model": {},
            "reasoning_log": [],
            "migration_plan": {},
            "generated_artifacts": {},
            "validation_results": [],
            "needs_refinement": False,
            "refinement_feedback": "",
            "refinement_count": 0,
            "pending_human_decisions": [],
            "human_responses": [],
            "messages": [],
        }
        assert state["normalized_model"] == '{"datasources": []}'
        assert state["semantic_graph_json"] == '{"nodes": [], "edges": []}'

    def test_normalized_model_is_str_type(self):
        from typing import get_type_hints
        hints = get_type_hints(MigrationState)
        assert hints["normalized_model"] is str

    def test_semantic_graph_json_is_str_type(self):
        from typing import get_type_hints
        hints = get_type_hints(MigrationState)
        assert hints["semantic_graph_json"] is str


class TestReasoningLogReducer:
    """Verify reasoning_log uses an append-only list reducer."""

    def test_reducer_appends_new_records(self):
        existing = [{"id": "r1", "phase": "analyze"}]
        new = [{"id": "r2", "phase": "generate"}]
        result = reasoning_log_reducer(existing, new)
        assert len(result) == 2
        assert result[0]["id"] == "r1"
        assert result[1]["id"] == "r2"

    def test_reducer_preserves_existing_records(self):
        existing = [{"id": "r1"}, {"id": "r2"}]
        new = [{"id": "r3"}]
        result = reasoning_log_reducer(existing, new)
        assert {"id": "r1"} in result
        assert {"id": "r2"} in result
        assert {"id": "r3"} in result

    def test_reducer_with_empty_existing(self):
        result = reasoning_log_reducer([], [{"id": "r1"}])
        assert result == [{"id": "r1"}]

    def test_reducer_with_empty_new(self):
        existing = [{"id": "r1"}]
        result = reasoning_log_reducer(existing, [])
        assert result == [{"id": "r1"}]

    def test_reducer_never_overwrites(self):
        existing = [{"id": "r1", "decision": "original"}]
        new = [{"id": "r1", "decision": "replacement"}]
        result = reasoning_log_reducer(existing, new)
        assert len(result) == 2
        assert any(r["decision"] == "original" for r in result)

    def test_reducer_is_same_as_operator_add(self):
        a = [{"id": "r1"}]
        b = [{"id": "r2"}]
        assert reasoning_log_reducer(a, b) == operator.add(a, b)


class TestDecisionOutputFields:
    """decision_log and unsupported_features fields with append-only reducers."""

    def test_decision_log_field_exists(self):
        annotations = MigrationState.__annotations__
        assert "decision_log" in annotations

    def test_unsupported_features_field_exists(self):
        annotations = MigrationState.__annotations__
        assert "unsupported_features" in annotations

    def test_decision_log_reducer_appends(self):
        from tableau_migrate.agent.state import decision_log_reducer
        existing = [{"object_id": "a"}]
        new = [{"object_id": "b"}]
        result = decision_log_reducer(existing, new)
        assert result == [{"object_id": "a"}, {"object_id": "b"}]

    def test_unsupported_features_reducer_appends(self):
        from tableau_migrate.agent.state import decision_log_reducer
        existing = [{"feature_type": "x"}]
        new = [{"feature_type": "y"}]
        result = decision_log_reducer(existing, new)
        assert result == [{"feature_type": "x"}, {"feature_type": "y"}]

    def test_decision_log_is_annotated_with_reducer(self):
        import typing
        hints = typing.get_type_hints(MigrationState, include_extras=True)
        ann = hints["decision_log"]
        assert hasattr(ann, "__metadata__"), (
            "decision_log should be Annotated with a reducer"
        )

    def test_unsupported_features_is_annotated_with_reducer(self):
        import typing
        hints = typing.get_type_hints(MigrationState, include_extras=True)
        ann = hints["unsupported_features"]
        assert hasattr(ann, "__metadata__"), (
            "unsupported_features should be Annotated with a reducer"
        )


class TestMigrationStateIsTypedDict:
    """Verify MigrationState is a proper TypedDict."""

    def test_is_typed_dict(self):
        assert hasattr(MigrationState, "__annotations__")
        assert hasattr(MigrationState, "__total__")
        assert issubclass(MigrationState, dict)

    def test_can_instantiate_as_dict(self):
        state: MigrationState = {
            "input_path": "/path/to/workbook.twb",
            "output_dir": "/path/to/output",
            "mode": "auto",
            "config": {},
            "raw_inventory": {},
            "semantic_model": {},
            "reasoning_log": [],
            "migration_plan": {},
            "generated_artifacts": {},
            "validation_results": [],
            "needs_refinement": False,
            "refinement_feedback": "",
            "refinement_count": 0,
            "pending_human_decisions": [],
            "human_responses": [],
            "messages": [],
        }
        assert state["mode"] == "auto"
        assert state["input_path"] == "/path/to/workbook.twb"
