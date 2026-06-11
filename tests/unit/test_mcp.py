"""Tests for Tableau MCP integration (Task 13)."""
import pytest
from tableau_migrate.agent.mcp import (
    build_tool_set,
    detect_mode,
    get_custom_tools,
    _normalize_relationship,
)


def _make_view_with_field(field_overrides: dict) -> dict:
    """Return a minimal view dict with one field, merged with overrides."""
    base_field = {
        "name": "is_profitable",
        "original_name": "Is Profitable",
        "lookml_type": "unsupported",
        "datatype": "string",
        "sql": "CASE WHEN SUM(profit) > 0 THEN 'Yes' ELSE 'No' END",
        "label": "Is Profitable",
        "description": None,
        "migration_risk": "high",
        "confidence": 0.6,
        "reasoning": "Aggregate in non-numeric dimension.",
        "needs_human_review": True,
        "formula": 'IF SUM([Profit]) > 0 THEN "Yes" ELSE "No" END',
        "primary_key": False,
        "hidden": False,
        "value_format_name": None,
        "timeframes": None,
        "measure_type": None,
        "is_parameter": False,
        "param_type": None,
        "param_default": None,
        "param_allowed_values": None,
    }
    return {
        "name": "sales_analytics",
        "source_datasource": "sales_analytics",
        "sql_table_name": "sales_analytics",
        "fields": [{**base_field, **field_overrides}],
        "hierarchies": [],
    }


def _wrap_view(view: dict) -> dict:
    return {"views": [view], "relationships": [], "warnings": []}


class TestMergePreservesUnsupportedFields:
    """_merge_semantic_model must never downgrade baseline-unsupported fields."""

    @pytest.mark.unit
    def test_llm_cannot_change_unsupported_to_dimension(self):
        """LLM reclassification from unsupported → dimension must be ignored."""
        from tableau_migrate.agent.mcp import _merge_semantic_model

        base = _wrap_view(_make_view_with_field({}))
        llm_override = _wrap_view(_make_view_with_field({
            "lookml_type": "dimension",
            "needs_human_review": False,
            "confidence": 0.95,
        }))
        merged = _merge_semantic_model(base, llm_override)
        field = merged["views"][0]["fields"][0]
        assert field["lookml_type"] == "unsupported"

    @pytest.mark.unit
    def test_llm_cannot_clear_needs_human_review_for_unsupported(self):
        """LLM must not clear needs_human_review on baseline-unsupported field."""
        from tableau_migrate.agent.mcp import _merge_semantic_model

        base = _wrap_view(_make_view_with_field({}))
        llm_override = _wrap_view(_make_view_with_field({
            "lookml_type": "dimension",
            "needs_human_review": False,
        }))
        merged = _merge_semantic_model(base, llm_override)
        field = merged["views"][0]["fields"][0]
        assert field["needs_human_review"] is True

    @pytest.mark.unit
    def test_llm_cannot_lower_migration_risk_for_unsupported(self):
        """migration_risk must remain high for baseline-unsupported fields."""
        from tableau_migrate.agent.mcp import _merge_semantic_model

        base = _wrap_view(_make_view_with_field({}))
        llm_override = _wrap_view(_make_view_with_field({
            "lookml_type": "dimension",
            "needs_human_review": False,
            "migration_risk": "low",
        }))
        merged = _merge_semantic_model(base, llm_override)
        field = merged["views"][0]["fields"][0]
        assert field["migration_risk"] == "high"

    @pytest.mark.unit
    def test_llm_enrichment_still_applied_for_non_unsupported_fields(self):
        """Non-unsupported fields still get LLM description/label overlaid."""
        from tableau_migrate.agent.mcp import _merge_semantic_model

        base_field = {
            "name": "profit",
            "original_name": "Profit",
            "lookml_type": "measure",
            "datatype": "real",
            "sql": "${TABLE}.profit",
            "label": "Profit",
            "description": None,
            "migration_risk": "low",
            "confidence": 0.9,
            "reasoning": "numeric measure",
            "needs_human_review": False,
            "formula": None,
            "primary_key": False,
            "hidden": False,
            "value_format_name": None,
            "timeframes": None,
            "measure_type": "sum",
            "is_parameter": False,
            "param_type": None,
            "param_default": None,
            "param_allowed_values": None,
        }
        base_view = {
            "name": "sales_analytics",
            "source_datasource": "sales_analytics",
            "sql_table_name": "sales_analytics",
            "fields": [base_field],
            "hierarchies": [],
        }
        base = _wrap_view(base_view)
        llm_view = dict(base_view)
        llm_view["fields"] = [
            {**base_field, "description": "Total profit for the order."}
        ]
        incoming = _wrap_view(llm_view)
        merged = _merge_semantic_model(base, incoming)
        field = merged["views"][0]["fields"][0]
        assert field["description"] == "Total profit for the order."


class TestNormalizeRelationship:
    def test_join_field_list_coerced_to_string(self):
        result = _normalize_relationship(
            {
                "left_view": "orders",
                "right_view": "customers",
                "join_field": ["region", "category"],
                "relationship": "many_to_one",
            }
        )
        assert result["join_field"] == "region, category"

    def test_join_field_string_unchanged(self):
        result = _normalize_relationship(
            {
                "left_view": "orders",
                "right_view": "customers",
                "join_field": "customer_id",
                "relationship": "many_to_one",
            }
        )
        assert result["join_field"] == "customer_id"

    def test_join_keys_alias_coerced(self):
        result = _normalize_relationship(
            {"left_view": "a", "right_view": "b", "join_keys": ["id"]}
        )
        assert result["join_field"] == "id"

    def test_defaults_applied(self):
        result = _normalize_relationship(
            {"left_view": "a", "right_view": "b"}
        )
        assert result["join_field"] == "unknown"
        assert result["relationship"] == "many_to_one"
        assert result["confidence"] == 0.7


class TestInputModeDetection:
    """Three input modes: offline, live, both."""

    def test_offline_mode_detected_when_only_path(self):
        mode = detect_mode(input_path="/some/file.twb", mcp_credentials=None)
        assert mode == "offline"

    def test_live_mode_detected_when_only_mcp_credentials(self):
        creds = {"server": "https://tableau.example.com", "token": "xxx"}
        mode = detect_mode(input_path=None, mcp_credentials=creds)
        assert mode == "live"

    def test_both_mode_detected_when_path_and_mcp_credentials(self):
        creds = {"server": "https://tableau.example.com", "token": "xxx"}
        mode = detect_mode(input_path="/some/file.twb", mcp_credentials=creds)
        assert mode == "both"

    def test_offline_mode_with_empty_credentials(self):
        mode = detect_mode(input_path="/some/file.twb", mcp_credentials={})
        assert mode == "offline"


class TestToolSetComposition:
    """Offline mode has only custom tools; live/both add MCP tools."""

    def test_offline_mode_returns_custom_tools_only(self):
        tools = build_tool_set(mode="offline", mcp_tools=[])
        names = [t.name for t in tools]
        assert "read_twb_file" in names
        assert "write_lookml_file" in names
        assert "validate_lookml_syntax" in names
        assert "check_field_references" in names
        assert "search_tableau_docs" in names
        assert "search_lookml_docs" in names

    def test_offline_mode_has_no_mcp_tools(self):
        tools = build_tool_set(mode="offline", mcp_tools=[])
        names = [t.name for t in tools]
        assert "tableau_mcp" not in names

    def test_live_mode_includes_mcp_tools(self):
        from unittest.mock import MagicMock
        fake_mcp_tool = MagicMock()
        fake_mcp_tool.name = "tableau_query"
        tools = build_tool_set(mode="live", mcp_tools=[fake_mcp_tool])
        names = [t.name for t in tools]
        assert "tableau_query" in names

    def test_both_mode_includes_custom_and_mcp_tools(self):
        from unittest.mock import MagicMock
        fake_mcp_tool = MagicMock()
        fake_mcp_tool.name = "tableau_get_datasources"
        tools = build_tool_set(mode="both", mcp_tools=[fake_mcp_tool])
        names = [t.name for t in tools]
        assert "read_twb_file" in names
        assert "tableau_get_datasources" in names


class TestMissingCredentials:
    """Missing MCP credentials fall back to offline mode."""

    def test_none_credentials_means_offline(self):
        mode = detect_mode(input_path="/path/to/file.twb",
                           mcp_credentials=None)
        assert mode == "offline"

    def test_custom_tools_are_always_available(self):
        tools = get_custom_tools()
        names = [t.name for t in tools]
        assert "read_twb_file" in names
        assert "write_lookml_file" in names
        assert "search_tableau_docs" in names
        assert "search_lookml_docs" in names


class TestMergeSemanticModelNewViews:
    """Regression: LLM-added views with sparse fields must be backfilled
    with required FieldSchema defaults so EnrichedSemanticModel validates."""

    def _minimal_base(self):
        return {
            "views": [{
                "name": "orders",
                "source_datasource": "orders_ds",
                "sql_table_name": "orders",
                "fields": [
                    {
                        "name": "sales", "original_name": "Sales",
                        "lookml_type": "measure", "datatype": "real",
                        "sql": "${TABLE}.sales", "label": "Sales",
                        "description": None, "migration_risk": "low",
                        "confidence": 1.0, "reasoning": "auto",
                        "needs_human_review": False, "formula": None,
                        "primary_key": False, "hidden": False,
                        "value_format_name": None, "timeframes": None,
                        "measure_type": "sum", "is_parameter": False,
                        "param_type": None, "param_default": None,
                        "param_allowed_values": None,
                    }
                ],
                "hierarchies": [],
            }],
            "relationships": [],
            "warnings": [],
        }

    def _sparse_new_view(self):
        """Simulate what the LLM generates: minimal fields, missing required attrs."""
        return {
            "name": "category_sales_by_category",
            "sql_table_name": None,
            "fields": [
                {"name": "category", "lookml_type": "dimension",
                 "primary_key": True},
                {"name": "total_sales", "lookml_type": "measure",
                 "description": "Sum of sales grouped by the derived table."},
            ],
        }

    @pytest.mark.unit
    def test_new_view_backfill_passes_schema_validation(self):
        """Merged model with sparse LLM-added view must validate as EnrichedSemanticModel."""
        from tableau_migrate.agent.mcp import _merge_semantic_model
        from tableau_migrate.agent.schemas import EnrichedSemanticModel

        base = self._minimal_base()
        incoming = dict(base)
        incoming["views"] = [base["views"][0], self._sparse_new_view()]

        merged = _merge_semantic_model(base, incoming)
        model = EnrichedSemanticModel(**merged)
        assert len(model.views) == 2

    @pytest.mark.unit
    def test_new_view_backfill_sets_source_datasource(self):
        """Merged model new view must have source_datasource set."""
        from tableau_migrate.agent.mcp import _merge_semantic_model

        base = self._minimal_base()
        incoming = dict(base)
        incoming["views"] = [base["views"][0], self._sparse_new_view()]

        merged = _merge_semantic_model(base, incoming)
        new_view = next(
            v for v in merged["views"] if v["name"] == "category_sales_by_category")
        assert "source_datasource" in new_view
        assert new_view["source_datasource"] != ""

    @pytest.mark.unit
    def test_new_view_field_backfill_sets_required_fields(self):
        """Fields in LLM-added views must have all required FieldSchema attrs."""
        from tableau_migrate.agent.mcp import _merge_semantic_model

        base = self._minimal_base()
        incoming = dict(base)
        incoming["views"] = [base["views"][0], self._sparse_new_view()]

        merged = _merge_semantic_model(base, incoming)
        new_view = next(
            v for v in merged["views"] if v["name"] == "category_sales_by_category")
        for field in new_view["fields"]:
            assert "original_name" in field
            assert "migration_risk" in field
            assert "confidence" in field
            assert "reasoning" in field
            assert "needs_human_review" in field
            assert "formula" in field
            assert "hidden" in field
            assert "value_format_name" in field
            assert "timeframes" in field
            assert "measure_type" in field
            assert "primary_key" in field

    @pytest.mark.unit
    def test_new_view_preserves_llm_supplied_fields(self):
        """Backfill must not overwrite values the LLM actually provided."""
        from tableau_migrate.agent.mcp import _merge_semantic_model

        base = self._minimal_base()
        incoming = dict(base)
        incoming["views"] = [base["views"][0], self._sparse_new_view()]

        merged = _merge_semantic_model(base, incoming)
        new_view = next(
            v for v in merged["views"] if v["name"] == "category_sales_by_category")
        cat_field = next(
            f for f in new_view["fields"] if f["name"] == "category")
        total_field = next(
            f for f in new_view["fields"] if f["name"] == "total_sales")
        assert cat_field["primary_key"] is True
        assert total_field["description"] == "Sum of sales grouped by the derived table."
