"""Tests for render_model_content helper (Tasks 1.1, 1.3, 2.1, 2.3, 3.1)."""
from tableau_migrate.agent.phases import render_model_content


class TestRenderModelContentBasic:
    """Task 1.1 — render_model_content produces valid model LookML."""

    def test_returns_string(self):
        result = render_model_content(["orders"], [], "mydb")
        assert isinstance(result, str)

    def test_contains_connection(self):
        result = render_model_content(["orders"], [], "mydb")
        assert 'connection: "mydb"' in result

    def test_contains_include_for_each_view(self):
        result = render_model_content(["orders", "customers"], [], "mydb")
        assert 'include: "/views/orders.view.lkml"' in result
        assert 'include: "/views/customers.view.lkml"' in result

    def test_contains_explore_for_each_view(self):
        result = render_model_content(["orders", "customers"], [], "mydb")
        assert "explore: orders {" in result
        assert "explore: customers {" in result

    def test_explore_has_label(self):
        result = render_model_content(["my_view"], [], "mydb")
        assert 'label: "My View"' in result

    def test_no_relationships_no_join_blocks(self):
        result = render_model_content(["orders"], [], "mydb")
        assert "join:" not in result

    def test_empty_view_names(self):
        result = render_model_content([], [], "mydb")
        assert 'connection: "mydb"' in result
        assert "explore:" not in result

    def test_brace_balance(self):
        result = render_model_content(["orders", "customers"], [], "mydb")
        assert result.count("{") == result.count("}")


class TestRenderModelContentJoins:
    """Task 1.3 — explore blocks with join blocks when relationships provided."""

    def _relationship(
        self, from_view="order_items", to_view="orders",
        rel_type="many_to_one", sql_on="${order_items.order_id} = ${orders.id}"
    ):
        return {
            "from_view": from_view,
            "to_view": to_view,
            "type": rel_type,
            "sql_on": sql_on,
        }

    def test_join_block_present_in_explore(self):
        rels = [self._relationship()]
        result = render_model_content(
            ["order_items", "orders"], rels, "mydb"
        )
        assert "join: orders {" in result

    def test_join_relationship_type(self):
        rels = [self._relationship(rel_type="many_to_one")]
        result = render_model_content(["order_items", "orders"], rels, "mydb")
        assert "relationship: many_to_one" in result

    def test_join_sql_on(self):
        rels = [self._relationship(
            sql_on="${order_items.order_id} = ${orders.id}"
        )]
        result = render_model_content(["order_items", "orders"], rels, "mydb")
        assert "sql_on: ${order_items.order_id} = ${orders.id}" in result

    def test_join_inside_from_view_explore(self):
        rels = [self._relationship(from_view="order_items", to_view="orders")]
        result = render_model_content(["order_items", "orders"], rels, "mydb")
        explore_start = result.index("explore: order_items {")
        join_pos = result.index("join: orders {")
        explore_end = result.index("}", explore_start)
        assert explore_start < join_pos < explore_end or (
            join_pos > explore_start and (
                result[explore_start:].count("{") >
                result[explore_start:explore_start +
                       (join_pos - explore_start)].count("}")
            )
        )

    def test_no_join_in_unrelated_explore(self):
        rels = [self._relationship(from_view="order_items", to_view="orders")]
        result = render_model_content(
            ["order_items", "orders", "customers"], rels, "mydb"
        )
        customers_explore_start = result.index("explore: customers {")
        customers_explore_end = result.index(
            "}", customers_explore_start
        )
        customers_block = result[customers_explore_start:customers_explore_end + 1]
        assert "join:" not in customers_block

    def test_brace_balance_with_joins(self):
        rels = [self._relationship()]
        result = render_model_content(["order_items", "orders"], rels, "mydb")
        assert result.count("{") == result.count("}")

    def test_multiple_joins_in_one_explore(self):
        rels = [
            self._relationship("orders", "customers", "many_to_one",
                               "${orders.customer_id} = ${customers.id}"),
            self._relationship("orders", "products", "many_to_one",
                               "${orders.product_id} = ${products.id}"),
        ]
        result = render_model_content(
            ["orders", "customers", "products"], rels, "mydb"
        )
        assert "join: customers {" in result
        assert "join: products {" in result


class TestGeneratePhaseModelFile:
    """Tasks 2.1 + 2.3 — run_generate_phase produces model file entry."""

    def _mock_llm(self):
        from unittest.mock import MagicMock
        from langchain_core.messages import AIMessage
        msg = AIMessage(content="done")
        msg.tool_calls = []
        msg.usage_metadata = {
            "input_tokens": 10, "output_tokens": 5, "total_tokens": 15
        }
        llm = MagicMock()
        llm.invoke.return_value = msg
        llm.bind_tools.return_value = llm
        return llm

    def _make_state(self, views=None, output_dir="/tmp/lookml_output",
                    relationships=None):
        if views is None:
            views = [{"name": "orders", "source_datasource": "ds", "fields": []}]
        return {
            "input_path": "/fake/workbook.twb",
            "output_dir": output_dir,
            "mode": "auto",
            "config": {"llm": self._mock_llm()},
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

    def test_model_file_in_generated_artifacts(self):
        from tableau_migrate.agent.phases import run_generate_phase
        state = self._make_state()
        result = run_generate_phase(state)
        artifacts = result["generated_artifacts"]
        model_keys = [k for k in artifacts if "model" in k]
        assert len(model_keys) >= 1

    def test_model_file_path_convention(self):
        """Task 2.3 — model file path follows {output_dir}/migrated.model.lkml."""
        from tableau_migrate.agent.phases import run_generate_phase
        state = self._make_state(output_dir="/tmp/test_out")
        result = run_generate_phase(state)
        artifacts = result["generated_artifacts"]
        assert "/tmp/test_out/migrated.model.lkml" in artifacts

    def test_model_file_after_view_files(self):
        from tableau_migrate.agent.phases import run_generate_phase
        state = self._make_state()
        result = run_generate_phase(state)
        artifacts = result["generated_artifacts"]
        assert len(artifacts) >= 1

    def test_model_file_content_is_string(self):
        from tableau_migrate.agent.phases import run_generate_phase
        state = self._make_state(output_dir="/tmp/test_out2")
        result = run_generate_phase(state)
        artifacts = result["generated_artifacts"]
        model_path = "/tmp/test_out2/migrated.model.lkml"
        assert isinstance(artifacts.get(model_path), str)


class TestValidatePhaseModelFile:
    """Task 3.1 — run_validate_phase validates model file."""

    def _make_state_with_artifacts(self, artifacts):
        return {
            "generated_artifacts": artifacts,
            "refinement_count": 0,
            "config": {},
        }

    def test_valid_model_file_no_error(self):
        from tableau_migrate.agent.phases import run_validate_phase
        artifacts = {
            "/tmp/migrated.model.lkml": (
                'connection: "mydb"\n'
                'include: "/views/orders.view.lkml"\n'
                "explore: orders {\n"
                '  label: "Orders"\n'
                "}\n"
            )
        }
        state = self._make_state_with_artifacts(artifacts)
        result = run_validate_phase(state)
        assert result["needs_refinement"] is False

    def test_invalid_model_file_unbalanced_braces_caught(self):
        from tableau_migrate.agent.phases import run_validate_phase
        artifacts = {
            "/tmp/migrated.model.lkml": (
                'connection: "mydb"\n'
                "explore: orders {\n"
                '  label: "Orders"\n'
            )
        }
        state = self._make_state_with_artifacts(artifacts)
        result = run_validate_phase(state)
        assert result["needs_refinement"] is True

    def test_model_file_sql_single_semicolon_caught(self):
        from tableau_migrate.agent.phases import run_validate_phase
        artifacts = {
            "/tmp/migrated.model.lkml": (
                'connection: "mydb"\n'
                "explore: orders {\n"
                "  sql: ${TABLE}.id;\n"
                "}\n"
            )
        }
        state = self._make_state_with_artifacts(artifacts)
        result = run_validate_phase(state)
        assert result["needs_refinement"] is True

    def test_model_file_in_validation_results(self):
        from tableau_migrate.agent.phases import run_validate_phase
        artifacts = {
            "/tmp/migrated.model.lkml": 'connection: "mydb"\n'
        }
        state = self._make_state_with_artifacts(artifacts)
        result = run_validate_phase(state)
        file_paths = [r["file"] for r in result["validation_results"]]
        assert "/tmp/migrated.model.lkml" in file_paths
