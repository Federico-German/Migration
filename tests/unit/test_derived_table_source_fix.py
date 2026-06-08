"""Tests for derived-table source view fix helpers and generate phase integration.

Tasks 1.1, 1.2, 3.1, 3.2 — RED phase (written before implementation).
"""
from unittest.mock import MagicMock
from langchain_core.messages import AIMessage


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_view(name, source_datasource, sql_table_name="some_table", fields=None):
    return {
        "name": name,
        "source_datasource": source_datasource,
        "sql_table_name": sql_table_name,
        "fields": fields or [],
        "hierarchies": [],
    }


def _make_derived_view(name, source_datasource, fields=None):
    """A derived-table view: sql_table_name is None."""
    return {
        "name": name,
        "source_datasource": source_datasource,
        "sql_table_name": None,
        "fields": fields or [],
        "hierarchies": [],
    }


def _make_relationship(left_view, right_view, join_field="id", relationship="many_to_one"):
    return {
        "left_view": left_view,
        "right_view": right_view,
        "join_field": join_field,
        "relationship": relationship,
        "confidence": 0.9,
        "reasoning": "test",
    }


# ---------------------------------------------------------------------------
# Task 1.1 — _resolve_parent_view_name
# ---------------------------------------------------------------------------

class TestResolveParentViewName:
    """TDD: RED tests for _resolve_parent_view_name."""

    def _call(self, view_name, views, relationships):
        from tableau_migrate.agent.phases import _resolve_parent_view_name
        return _resolve_parent_view_name(view_name, views, relationships)

    def test_finds_parent_via_relationship_right_view_match(self):
        """relationship where right_view == view_name → returns left_view."""
        views = [
            _make_view("edge_case_superstore", "Edge Case Superstore"),
            _make_derived_view("region_category_total_sales",
                               "Edge Case Superstore"),
        ]
        relationships = [
            _make_relationship("edge_case_superstore",
                               "region_category_total_sales"),
        ]
        result = self._call("region_category_total_sales",
                            views, relationships)
        assert result == "edge_case_superstore"

    def test_relationship_takes_priority_over_fallback(self):
        """When a relationship exists AND source_datasource matches something else,
        the relationship path wins."""
        views = [
            _make_view("edge_case_superstore", "Edge Case Superstore"),
            _make_view("other_view", "Edge Case Superstore"),
            _make_derived_view("region_category_total_sales",
                               "Edge Case Superstore"),
        ]
        relationships = [
            _make_relationship("edge_case_superstore",
                               "region_category_total_sales"),
        ]
        result = self._call("region_category_total_sales",
                            views, relationships)
        assert result == "edge_case_superstore"

    def test_falls_back_to_source_datasource_match_against_non_derived_views(self):
        """When no relationship matches, falls back to source_datasource match
        against views that have a non-null sql_table_name."""
        views = [
            _make_view("edge_case_superstore", "Edge Case Superstore"),
            _make_derived_view("region_category_total_sales",
                               "Edge Case Superstore"),
        ]
        relationships = []
        result = self._call("region_category_total_sales",
                            views, relationships)
        assert result == "edge_case_superstore"

    def test_returns_none_when_no_match(self):
        """Returns None if neither relationship nor fallback can find a match."""
        views = [
            _make_view("orders", "Orders"),
            _make_derived_view("region_category_total_sales",
                               "Edge Case Superstore"),
        ]
        relationships = []
        result = self._call("region_category_total_sales",
                            views, relationships)
        assert result is None

    def test_ignores_other_derived_tables_in_fallback(self):
        """Fallback must skip views whose sql_table_name is None (derived tables)."""
        views = [
            _make_derived_view("another_derived", "Edge Case Superstore"),
            _make_view("edge_case_superstore", "Edge Case Superstore"),
            _make_derived_view("region_category_total_sales",
                               "Edge Case Superstore"),
        ]
        relationships = []
        result = self._call("region_category_total_sales",
                            views, relationships)
        assert result == "edge_case_superstore"

    def test_returns_none_when_only_derived_tables_match_source_datasource(self):
        """If fallback only finds other derived-table views, return None."""
        views = [
            _make_derived_view("another_derived", "Edge Case Superstore"),
            _make_derived_view("region_category_total_sales",
                               "Edge Case Superstore"),
        ]
        relationships = []
        result = self._call("region_category_total_sales",
                            views, relationships)
        assert result is None


# ---------------------------------------------------------------------------
# Task 1.2 — _fix_derived_table_source
# ---------------------------------------------------------------------------

class TestFixDerivedTableSource:
    """TDD: RED tests for _fix_derived_table_source."""

    def _call(self, content, parent_view_name):
        from tableau_migrate.agent.phases import _fix_derived_table_source
        return _fix_derived_table_source(content, parent_view_name)

    def test_replaces_wrong_view_name(self):
        content = "view: region_category_total_sales {\n  derived_table: {\n    sql: SELECT * FROM ${order.SQL_TABLE_NAME} ;;\n  }\n}"
        result = self._call(content, "edge_case_superstore")
        assert "${edge_case_superstore.SQL_TABLE_NAME}" in result
        assert "${order.SQL_TABLE_NAME}" not in result

    def test_leaves_correct_reference_unchanged(self):
        content = "view: region_category_total_sales {\n  derived_table: {\n    sql: SELECT * FROM ${edge_case_superstore.SQL_TABLE_NAME} ;;\n  }\n}"
        result = self._call(content, "edge_case_superstore")
        assert result == content

    def test_handles_multiline_sql(self):
        content = (
            "view: region_category_total_sales {\n"
            "  derived_table: {\n"
            "    sql:\n"
            "      SELECT region, category, SUM(sales) AS total_sales\n"
            "      FROM ${order.SQL_TABLE_NAME}\n"
            "      GROUP BY 1, 2 ;;\n"
            "  }\n"
            "}"
        )
        result = self._call(content, "edge_case_superstore")
        assert "${edge_case_superstore.SQL_TABLE_NAME}" in result
        assert "${order.SQL_TABLE_NAME}" not in result

    def test_returns_content_unchanged_when_no_sql_table_name_reference(self):
        content = "view: orders {\n  sql_table_name: orders ;;\n}"
        result = self._call(content, "edge_case_superstore")
        assert result == content

    def test_patches_multiple_references(self):
        content = (
            "view: multi {\n"
            "  derived_table: {\n"
            "    sql: SELECT a.* FROM ${superstore.SQL_TABLE_NAME} a\n"
            "         JOIN ${superstore.SQL_TABLE_NAME} b ON a.id = b.id ;;\n"
            "  }\n"
            "}"
        )
        result = self._call(content, "edge_case_superstore")
        assert result.count("${edge_case_superstore.SQL_TABLE_NAME}") == 2
        assert "${superstore.SQL_TABLE_NAME}" not in result


# ---------------------------------------------------------------------------
# Task 3.1 & 3.2 — run_generate_phase integration
# ---------------------------------------------------------------------------

def _make_ai_done():
    msg = AIMessage(content="done")
    msg.tool_calls = []
    msg.usage_metadata = {
        "input_tokens": 5, "output_tokens": 3, "total_tokens": 8
    }
    return msg


def _mock_llm_writing(content_to_write: str, path: str, prefix_done: int = 0):
    """Returns a mock LLM that calls write_lookml_file after prefix_done responses.

    Args:
        content_to_write: Content passed to write_lookml_file tool call.
        path: Path passed to write_lookml_file tool call.
        prefix_done: Number of 'done' responses to emit before the write
            sequence (one per extra view processed before the target view).
    """
    def make_ai_with_tool_call():
        msg = AIMessage(content="")
        msg.tool_calls = [
            {
                "name": "write_lookml_file",
                "args": {"path": path, "content": content_to_write},
                "id": "call_001",
                "type": "tool_call",
            }
        ]
        msg.usage_metadata = {
            "input_tokens": 20,
            "output_tokens": 50,
            "total_tokens": 70,
        }
        return msg

    llm = MagicMock()
    llm.bind_tools.return_value = llm
    llm.invoke.side_effect = (
        [_make_ai_done() for _ in range(prefix_done)]
        + [make_ai_with_tool_call(), _make_ai_done()]
    )
    return llm


def _make_generate_state(views, relationships=None, llm=None):
    if llm is None:
        msg = AIMessage(content="done")
        msg.tool_calls = []
        msg.usage_metadata = {"input_tokens": 5,
                              "output_tokens": 3, "total_tokens": 8}
        llm = MagicMock()
        llm.bind_tools.return_value = llm
        llm.invoke.return_value = msg

    return {
        "input_path": "/fake/workbook.twb",
        "output_dir": "/tmp/lookml_output",
        "mode": "auto",
        "config": {"llm": llm},
        "raw_inventory": {},
        "semantic_model": {
            "views": views,
            "relationships": relationships or [],
        },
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


class TestGeneratePhaseFixesDerivedTableSource:
    """Task 3.1: run_generate_phase patches wrong FROM ${...}.SQL_TABLE_NAME."""

    def test_patches_wrong_sql_table_name_in_derived_table_artifact(self, tmp_path):
        """LLM writes ${order.SQL_TABLE_NAME}; after phase, artifact has correct name."""
        from tableau_migrate.agent.phases import run_generate_phase

        view_name = "region_category_total_sales"
        output_path = f"{tmp_path}/{view_name}.view.lkml"
        wrong_content = (
            "view: region_category_total_sales {\n"
            "  derived_table: {\n"
            "    sql: SELECT * FROM ${order.SQL_TABLE_NAME} ;;\n"
            "  }\n"
            "}"
        )

        llm = _mock_llm_writing(wrong_content, output_path, prefix_done=1)

        views = [
            _make_view("edge_case_superstore",
                       "Edge Case Superstore", "edge_case_superstore"),
            _make_derived_view(view_name, "Edge Case Superstore"),
        ]
        relationships = [
            _make_relationship("edge_case_superstore", view_name),
        ]

        state = _make_generate_state(views, relationships, llm)
        state["output_dir"] = str(tmp_path)

        result = run_generate_phase(state)

        artifacts = result["generated_artifacts"]
        view_artifact_key = next(
            (k for k in artifacts if view_name in k and k.endswith(".view.lkml")), None
        )
        assert view_artifact_key is not None, "No view artifact found"
        assert "${edge_case_superstore.SQL_TABLE_NAME}" in artifacts[view_artifact_key]
        assert "${order.SQL_TABLE_NAME}" not in artifacts[view_artifact_key]

    def test_non_derived_table_view_unaffected(self, tmp_path):
        """Non-derived views are not touched by the post-processing."""
        from tableau_migrate.agent.phases import run_generate_phase

        view_name = "orders"
        output_path = f"{tmp_path}/{view_name}.view.lkml"
        content = "view: orders {\n  sql_table_name: orders ;;\n}"

        llm = _mock_llm_writing(content, output_path)

        views = [_make_view(view_name, "Orders", "orders")]
        state = _make_generate_state(views, [], llm)
        state["output_dir"] = str(tmp_path)

        result = run_generate_phase(state)
        artifacts = result["generated_artifacts"]
        view_artifact_key = next(
            (k for k in artifacts if view_name in k and k.endswith(".view.lkml")), None
        )
        assert view_artifact_key is not None
        assert artifacts[view_artifact_key] == content


class TestGeneratePhaseIncludesParentViewHint:
    """Task 3.2: run_generate_phase includes parent view name in user message for derived tables."""

    def test_user_message_contains_parent_view_hint_for_derived_table(self, tmp_path):
        """LLM invoke args include 'parent view' hint when view is derived table."""
        from tableau_migrate.agent.phases import run_generate_phase

        view_name = "region_category_total_sales"
        output_path = f"{tmp_path}/{view_name}.view.lkml"
        content = "view: region_category_total_sales {\n  derived_table: {\n    sql: SELECT * FROM ${edge_case_superstore.SQL_TABLE_NAME} ;;\n  }\n}"

        llm = _mock_llm_writing(content, output_path, prefix_done=1)

        views = [
            _make_view("edge_case_superstore",
                       "Edge Case Superstore", "edge_case_superstore"),
            _make_derived_view(view_name, "Edge Case Superstore"),
        ]
        relationships = [
            _make_relationship("edge_case_superstore", view_name),
        ]

        state = _make_generate_state(views, relationships, llm)
        state["output_dir"] = str(tmp_path)

        run_generate_phase(state)

        # Index 0 = parent (non-derived) view; index 1 = derived view call
        derived_invoke_args = llm.invoke.call_args_list[1]
        messages_arg = derived_invoke_args[0][0]
        # Find message that contains the explicit parent hint phrase
        hint_phrase = "The parent view name is 'edge_case_superstore'"
        hint_found = any(
            hasattr(msg, "content") and hint_phrase in msg.content
            for msg in messages_arg
        )
        assert hint_found, (
            f"Expected user message to contain: {hint_phrase!r}"
        )

    def test_user_message_no_parent_hint_when_not_derived(self, tmp_path):
        """Non-derived table views: no parent hint injected into user message."""
        from tableau_migrate.agent.phases import run_generate_phase

        view_name = "orders"
        output_path = f"{tmp_path}/{view_name}.view.lkml"
        content = "view: orders {\n  sql_table_name: orders ;;\n}"

        llm = _mock_llm_writing(content, output_path)

        views = [_make_view(view_name, "Orders", "orders")]
        state = _make_generate_state(views, [], llm)
        state["output_dir"] = str(tmp_path)

        run_generate_phase(state)

        first_invoke_args = llm.invoke.call_args_list[0]
        messages_arg = first_invoke_args[0][0]
        combined = " ".join(
            msg.content for msg in messages_arg if hasattr(msg, "content")
        )
        assert "parent view name" not in combined.lower()


# ---------------------------------------------------------------------------
# _resolve_derived_table_sql_columns
# ---------------------------------------------------------------------------

class TestResolveDerivedTableSqlColumns:
    """RED tests for _resolve_derived_table_sql_columns.

    The helper inspects the view's fields, finds those whose sql matches
    AGG(${TABLE}.column), and returns a mapping:
        { field_name -> (agg_func_upper, raw_column) }
    """

    def _call(self, view):
        from tableau_migrate.agent.phases import _resolve_derived_table_sql_columns
        return _resolve_derived_table_sql_columns(view)

    def _field(self, name, sql):
        return {
            "name": name,
            "sql": sql,
            "lookml_type": "dimension",
            "datatype": "real",
        }

    def test_extracts_sum_column(self):
        view = {
            "name": "region_category_sales_fixed_dt",
            "fields": [
                self._field("region", "${TABLE}.region"),
                self._field("category", "${TABLE}.category"),
                self._field("region_category_sales", "SUM(${TABLE}.sales)"),
            ],
        }
        result = self._call(view)
        assert result == {"region_category_sales": ("SUM", "sales")}

    def test_extracts_avg_column(self):
        view = {
            "name": "avg_sales_per_segment",
            "fields": [
                self._field("segment", "${TABLE}.segment"),
                self._field("avg_sales_per_segment", "AVG(${TABLE}.sales)"),
            ],
        }
        result = self._call(view)
        assert result == {"avg_sales_per_segment": ("AVG", "sales")}

    def test_extracts_count_column(self):
        view = {
            "name": "order_count",
            "fields": [
                self._field("region", "${TABLE}.region"),
                self._field("order_count", "COUNT(${TABLE}.order_id)"),
            ],
        }
        result = self._call(view)
        assert result == {"order_count": ("COUNT", "order_id")}

    def test_ignores_non_aggregate_fields(self):
        view = {
            "name": "orders",
            "fields": [
                self._field("region", "${TABLE}.region"),
                self._field("sales", "${TABLE}.sales"),
            ],
        }
        result = self._call(view)
        assert result == {}

    def test_returns_empty_for_no_fields(self):
        view = {"name": "empty_view", "fields": []}
        result = self._call(view)
        assert result == {}

    def test_returns_empty_when_sql_is_none(self):
        view = {
            "name": "v",
            "fields": [{"name": "f", "sql": None, "lookml_type": "dimension"}],
        }
        result = self._call(view)
        assert result == {}

    def test_multiple_aggregated_fields(self):
        view = {
            "name": "multi_agg",
            "fields": [
                self._field("region", "${TABLE}.region"),
                self._field("total_sales", "SUM(${TABLE}.sales)"),
                self._field("avg_discount", "AVG(${TABLE}.discount)"),
            ],
        }
        result = self._call(view)
        assert result == {
            "total_sales": ("SUM", "sales"),
            "avg_discount": ("AVG", "discount"),
        }


# ---------------------------------------------------------------------------
# _fix_derived_table_sql_body
# ---------------------------------------------------------------------------

class TestFixDerivedTableSqlBody:
    """RED tests for _fix_derived_table_sql_body.

    Given a column_map of { alias -> (AGG, raw_col) }, replaces
    AGG(alias) with AGG(raw_col) AS alias in the derived_table sql block.
    """

    def _call(self, content, column_map):
        from tableau_migrate.agent.phases import _fix_derived_table_sql_body
        return _fix_derived_table_sql_body(content, column_map)

    def test_fixes_sum_alias_used_as_source_column(self):
        content = (
            "view: region_category_total_sales {\n"
            "  derived_table: {\n"
            "    sql: SELECT region, category,"
            " SUM(total_sales) AS total_sales\n"
            "         FROM ${edge_case_superstore.SQL_TABLE_NAME}\n"
            "         GROUP BY region, category ;;\n"
            "  }\n"
            "}"
        )
        column_map = {"total_sales": ("SUM", "sales")}
        result = self._call(content, column_map)
        assert "SUM(sales) AS total_sales" in result
        assert "SUM(total_sales)" not in result

    def test_fixes_avg_alias(self):
        content = (
            "view: avg_sales {\n"
            "  derived_table: {\n"
            "    sql: SELECT segment, AVG(avg_sales) AS avg_sales\n"
            "         FROM ${parent.SQL_TABLE_NAME}\n"
            "         GROUP BY segment ;;\n"
            "  }\n"
            "}"
        )
        column_map = {"avg_sales": ("AVG", "sales")}
        result = self._call(content, column_map)
        assert "AVG(sales) AS avg_sales" in result
        assert "AVG(avg_sales)" not in result

    def test_leaves_correct_sql_unchanged(self):
        content = (
            "view: region_category_total_sales {\n"
            "  derived_table: {\n"
            "    sql: SELECT region, SUM(sales) AS total_sales\n"
            "         FROM ${parent.SQL_TABLE_NAME} GROUP BY region ;;\n"
            "  }\n"
            "}"
        )
        column_map = {"total_sales": ("SUM", "sales")}
        result = self._call(content, column_map)
        assert result == content

    def test_no_op_when_column_map_empty(self):
        content = "view: v {\n  derived_table: {\n    sql: SELECT * ;;\n  }\n}"
        result = self._call(content, {})
        assert result == content

    def test_case_insensitive_agg_match(self):
        content = (
            "view: v {\n"
            "  derived_table: {\n"
            "    sql: SELECT region, sum(total_sales) AS total_sales\n"
            "         FROM ${p.SQL_TABLE_NAME} GROUP BY region ;;\n"
            "  }\n"
            "}"
        )
        column_map = {"total_sales": ("SUM", "sales")}
        result = self._call(content, column_map)
        assert "SUM(sales) AS total_sales" in result
        assert "sum(total_sales)" not in result

    def test_already_aliased_correctly_not_duplicated(self):
        """SUM(sales) AS total_sales already correct — no double-alias inserted."""
        content = (
            "view: v {\n"
            "  derived_table: {\n"
            "    sql: SELECT SUM(sales) AS total_sales\n"
            "         FROM ${p.SQL_TABLE_NAME} ;;\n"
            "  }\n"
            "}"
        )
        column_map = {"total_sales": ("SUM", "sales")}
        result = self._call(content, column_map)
        assert result.count("AS total_sales") == 1
        assert "SUM(sales)" in result
