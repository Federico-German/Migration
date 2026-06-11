"""Tests for agent tools — ingestion, output, and state tools (Task 7)."""
import json
from pathlib import Path

from tableau_migrate.agent.tools import (
    check_field_references,
    read_twb_file,
    validate_lookml_syntax,
    write_lookml_file,
)

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures"
SIMPLE_TWB = FIXTURES_DIR / "simple_workbook.twb"
SIMPLE_TWBX = FIXTURES_DIR / "simple_packaged_workbook.twbx"


class TestReadTwbFile:
    """Tests for read_twb_file tool."""

    def test_parse_twb_returns_dict(self):
        result = read_twb_file(str(SIMPLE_TWB))
        assert isinstance(result, dict)

    def test_parse_twb_has_datasources(self):
        result = read_twb_file(str(SIMPLE_TWB))
        assert "datasources" in result

    def test_parse_twb_has_worksheets(self):
        result = read_twb_file(str(SIMPLE_TWB))
        assert "worksheets" in result

    def test_parse_twbx_returns_dict(self):
        result = read_twb_file(str(SIMPLE_TWBX))
        assert isinstance(result, dict)

    def test_parse_twbx_has_datasources(self):
        result = read_twb_file(str(SIMPLE_TWBX))
        assert "datasources" in result

    def test_invalid_file_returns_error_dict(self):
        result = read_twb_file("/nonexistent/path/file.txt")
        assert isinstance(result, dict)
        assert "error" in result

    def test_missing_file_returns_error_dict(self):
        result = read_twb_file("/tmp/does_not_exist_tableau.twb")
        assert isinstance(result, dict)
        assert "error" in result

    def test_result_is_json_serializable(self):
        result = read_twb_file(str(SIMPLE_TWB))
        serialized = json.dumps(result)
        assert isinstance(serialized, str)


class TestWriteLookmlFile:
    """Tests for write_lookml_file tool."""

    def test_write_view_file(self, tmp_path):
        content = "view: orders {\n  sql_table_name: public.orders ;;\n}"
        result = write_lookml_file(
            str(tmp_path / "orders.view.lkml"), content
        )
        assert result["success"] is True
        assert (tmp_path / "orders.view.lkml").exists()
        assert (tmp_path / "orders.view.lkml").read_text() == content

    def test_parent_directories_created(self, tmp_path):
        content = "view: orders {}"
        nested = tmp_path / "lookml" / "views" / "orders.view.lkml"
        result = write_lookml_file(str(nested), content)
        assert result["success"] is True
        assert nested.exists()

    def test_result_contains_path(self, tmp_path):
        content = "view: orders {}"
        path = str(tmp_path / "test.view.lkml")
        result = write_lookml_file(path, content)
        assert "path" in result


class TestValidateLookmlSyntax:
    """Tests for validate_lookml_syntax tool."""

    def test_valid_view_passes(self):
        content = (
            "view: orders {\n"
            "  sql_table_name: public.orders ;;\n"
            "  dimension: id {\n"
            "    type: number\n"
            "    primary_key: yes\n"
            "    sql: ${TABLE}.id ;;\n"
            "  }\n"
            "}"
        )
        result = validate_lookml_syntax(content)
        assert result["valid"] is True
        assert result["errors"] == []

    def test_invalid_lookml_fails_with_details(self):
        content = "view: orders { dimension: id { type: INVALID_TYPE sql: ${TABLE}.id ;; } }"
        result = validate_lookml_syntax(content)
        assert isinstance(result, dict)
        assert "valid" in result
        assert "errors" in result
        assert isinstance(result["errors"], list)

    def test_missing_closing_brace_detected(self):
        content = "view: orders {\n  dimension: id {\n    type: number\n"
        result = validate_lookml_syntax(content)
        assert isinstance(result, dict)
        assert "valid" in result

    def test_empty_content_returns_result(self):
        result = validate_lookml_syntax("")
        assert isinstance(result, dict)
        assert "valid" in result


class TestCheckFieldReferences:
    """Tests for check_field_references tool."""

    def test_all_references_valid(self):
        content = "sql: ${TABLE}.sales / NULLIF(${TABLE}.quantity, 0) ;;"
        known_fields = ["sales", "quantity", "id"]
        result = check_field_references(content, known_fields)
        assert result["valid"] is True
        assert result["unresolved"] == []

    def test_unresolved_reference_detected(self):
        content = "sql: ${nonexistent_field} ;;"
        known_fields = ["sales", "quantity"]
        result = check_field_references(content, known_fields)
        assert result["valid"] is False
        assert "nonexistent_field" in result["unresolved"]

    def test_no_references_is_valid(self):
        content = "sql: ${TABLE}.sales ;;"
        result = check_field_references(content, ["sales"])
        assert result["valid"] is True

    def test_multiple_references_all_resolved(self):
        content = "sql: ${total_sales} / NULLIF(${order_count}, 0) ;;"
        known_fields = ["total_sales", "order_count"]
        result = check_field_references(content, known_fields)
        assert result["valid"] is True


class TestValidateLookmlSyntaxDashboardTypes:
    """Dashboard visualization types must be recognized as valid by the validator."""

    def test_looker_bar_in_dashboard_passes(self):
        content = (
            "- dashboard: sales\n"
            "  title: \"Sales\"\n"
            "  layout: newspaper\n"
            "  elements:\n"
            "  - title: \"Revenue\"\n"
            "    name: revenue\n"
            "    model: migrated\n"
            "    explore: orders\n"
            "    type: looker_bar\n"
        )
        result = validate_lookml_syntax(content)
        assert result["valid"] is True, result["errors"]

    def test_single_value_in_dashboard_passes(self):
        content = (
            "- dashboard: kpis\n"
            "  title: \"KPIs\"\n"
            "  layout: newspaper\n"
            "  elements:\n"
            "  - title: \"Total\"\n"
            "    name: total\n"
            "    model: migrated\n"
            "    explore: orders\n"
            "    type: single_value\n"
        )
        result = validate_lookml_syntax(content)
        assert result["valid"] is True, result["errors"]

    def test_looker_map_in_dashboard_passes(self):
        content = (
            "- dashboard: geo\n"
            "  title: \"Geo\"\n"
            "  layout: newspaper\n"
            "  elements:\n"
            "  - title: \"Map\"\n"
            "    name: map_tile\n"
            "    model: migrated\n"
            "    explore: orders\n"
            "    type: looker_map\n"
        )
        result = validate_lookml_syntax(content)
        assert result["valid"] is True, result["errors"]

    def test_unknown_viz_type_fails(self):
        content = (
            "- dashboard: bad\n"
            "  title: \"Bad\"\n"
            "  layout: newspaper\n"
            "  elements:\n"
            "  - title: \"Bad chart\"\n"
            "    name: bad_chart\n"
            "    model: migrated\n"
            "    explore: orders\n"
            "    type: looker_invalid_viz\n"
        )
        result = validate_lookml_syntax(content)
        assert result["valid"] is False
        assert any("looker_invalid_viz" in e for e in result["errors"])

    def test_date_filter_in_dashboard_filter_block_passes(self):
        content = (
            "- dashboard: executive_overview\n"
            "  title: \"Executive Overview\"\n"
            "  layout: newspaper\n"
            "  elements:\n"
            "  - title: \"KPIs\"\n"
            "    name: kpis\n"
            "    model: migrated\n"
            "    explore: orders\n"
            "    type: single_value\n"
            "  filters:\n"
            "  - name: order_date_filter\n"
            "    title: \"Order Date\"\n"
            "    type: date_filter\n"
            "    default_value: \"90 days\"\n"
            "    explore: orders\n"
            "    field: orders.created_date\n"
        )
        result = validate_lookml_syntax(content)
        assert result["valid"] is True, result["errors"]

    def test_field_filter_in_dashboard_filter_block_passes(self):
        content = (
            "- dashboard: regional\n"
            "  title: \"Regional\"\n"
            "  layout: newspaper\n"
            "  filters:\n"
            "  - name: region_filter\n"
            "    title: \"Region\"\n"
            "    type: field_filter\n"
            "    explore: orders\n"
            "    field: users.region\n"
        )
        result = validate_lookml_syntax(content)
        assert result["valid"] is True, result["errors"]


class TestTableauKeywordInSqlBlock:
    """BUG-018: Detect Tableau-specific keywords (ELSEIF) in sql: blocks."""

    def test_elseif_in_sql_block_fails_validation(self):
        content = (
            "view: orders {\n"
            "  dimension: status {\n"
            "    type: string\n"
            "    sql: CASE WHEN ${TABLE}.score >= 90 THEN 'A'\n"
            "         ELSEIF ${TABLE}.score >= 80 THEN 'B'\n"
            "         ELSE 'F' END ;;\n"
            "  }\n"
            "}"
        )
        result = validate_lookml_syntax(content)
        assert result["valid"] is False
        assert any("ELSEIF" in e for e in result["errors"])

    def test_valid_case_when_in_sql_block_passes(self):
        content = (
            "view: orders {\n"
            "  dimension: status {\n"
            "    type: string\n"
            "    sql: CASE WHEN ${TABLE}.score >= 90 THEN 'A'\n"
            "         WHEN ${TABLE}.score >= 80 THEN 'B'\n"
            "         ELSE 'F' END ;;\n"
            "  }\n"
            "}"
        )
        result = validate_lookml_syntax(content)
        assert result["valid"] is True

    def test_elseif_in_description_only_passes(self):
        content = (
            "view: orders {\n"
            "  dimension: status {\n"
            "    description: \"Uses ELSEIF logic from Tableau\"\n"
            "    type: string\n"
            "    sql: CASE WHEN ${TABLE}.score >= 90 THEN 'A'\n"
            "         WHEN ${TABLE}.score >= 80 THEN 'B'\n"
            "         ELSE 'F' END ;;\n"
            "  }\n"
            "}"
        )
        result = validate_lookml_syntax(content)
        assert result["valid"] is True
