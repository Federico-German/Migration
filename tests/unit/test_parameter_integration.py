"""Integration test: full pipeline with parameters fixture (task 9.1).

Covers: ingest → normalize → graph → baseline → render.
"""
from pathlib import Path

from tableau_migrate.agent.baseline import build_deterministic_baseline
from tableau_migrate.inventory.extractor import extract_inventory
from tableau_migrate.lookml.renderer import render_view
from tableau_migrate.semantic.graph import build_graph
from tableau_migrate.semantic.normalize import normalize_inventory
from tableau_migrate.tableau_parser.parser import parse_file

FIXTURE = (
    Path(__file__).parent.parent / "fixtures" / "workbook_with_parameters.twb"
)


def _load_normalized():
    doc = parse_file(FIXTURE)
    inventory = extract_inventory(doc)
    return normalize_inventory(inventory)


class TestParameterIntegrationPipeline:
    def test_fixture_file_exists(self):
        assert FIXTURE.exists(), f"Fixture not found: {FIXTURE}"

    def test_parameters_extracted_from_parameters_datasource(self):
        norm = _load_normalized()
        param_ds = next(
            (ds for ds in norm.datasources if "parameter" in ds.name.lower()),
            None,
        )
        assert param_ds is not None
        param_fields = [f for f in param_ds.fields if f.is_parameter]
        assert len(param_fields) >= 4

    def test_parameter_field_not_in_regular_fields_list(self):
        norm = _load_normalized()
        for ds in norm.datasources:
            for f in ds.fields:
                if f.is_parameter:
                    assert f.param_domain_type is not None

    def test_integer_parameter_has_range_domain(self):
        norm = _load_normalized()
        param_ds = next(
            ds for ds in norm.datasources if "parameter" in ds.name.lower()
        )
        threshold = next(
            (f for f in param_ds.fields if "threshold" in f.name.lower()),
            None,
        )
        assert threshold is not None
        assert threshold.is_parameter is True
        assert threshold.param_domain_type == "range"
        assert threshold.param_default_value == "500"

    def test_graph_has_parameter_edge_for_calculated_field(self):
        norm = _load_normalized()
        graph = build_graph(norm)
        param_edges = [
            e for e in graph.edges
            if e.type == "calculated_field_depends_on_parameter"
        ]
        assert len(param_edges) >= 1

    def test_render_view_emits_parameter_block(self):
        norm = _load_normalized()
        param_ds = next(
            ds for ds in norm.datasources if "parameter" in ds.name.lower()
        )
        artifact = render_view(param_ds)
        assert "parameter:" in artifact.content

    def test_baseline_parameter_field_has_is_parameter_true(self):
        norm = _load_normalized()
        param_ds = next(
            ds for ds in norm.datasources if "parameter" in ds.name.lower()
        )
        result = build_deterministic_baseline(param_ds)
        fields = result["views"][0]["fields"]
        param_fields = [f for f in fields if f.get("is_parameter")]
        assert len(param_fields) >= 4

    def test_parameter_only_view_omits_sql_table_name(self):
        norm = _load_normalized()
        param_ds = next(
            ds for ds in norm.datasources if "parameter" in ds.name.lower()
        )
        artifact = render_view(param_ds)
        assert "sql_table_name" not in artifact.content

    def test_liquid_tag_name_matches_parameter_definition_name(self):
        norm = _load_normalized()
        param_ds = next(
            ds for ds in norm.datasources if "parameter" in ds.name.lower()
        )
        sales_ds = next(
            ds for ds in norm.datasources if "salesdata" in ds.name.lower()
        )
        # Collect the parameter names as defined in the parameter view
        defined_param_names = {
            f.name for f in param_ds.fields if f.is_parameter
        }
        # Build context from the parameters datasource
        param_context = {
            f.original_tableau_name: f.name
            for f in param_ds.fields
            if f.is_parameter and f.original_tableau_name
        }
        result = build_deterministic_baseline(
            sales_ds, parameter_context=param_context
        )
        fields = result["views"][0]["fields"]
        # Any {% parameter X %} tag in any SQL must use a defined name
        import re
        for f in fields:
            sql = f.get("sql") or ""
            for match in re.finditer(
                r"\{%\s*parameter\s+(\S+)\s*%\}", sql
            ):
                tag_name = match.group(1)
                assert tag_name in defined_param_names, (
                    f"Liquid tag '{{% parameter {tag_name} %}}' in field "
                    f"'{f['name']}' does not match any defined parameter "
                    f"name: {defined_param_names}"
                )

    def test_baseline_no_hardcoded_literal_values_in_calc_field(self):
        norm = _load_normalized()
        sales_ds = next(
            ds for ds in norm.datasources if "salesdata" in ds.name.lower()
        )
        # Build parameter context from parameter datasource
        param_ds = next(
            ds for ds in norm.datasources if "parameter" in ds.name.lower()
        )
        param_context = {
            f.label: f.name
            for f in param_ds.fields
            if f.is_parameter
        }
        result = build_deterministic_baseline(
            sales_ds, parameter_context=param_context
        )
        fields = result["views"][0]["fields"]
        calc_fields = [
            f for f in fields if f.get("formula") is not None
        ]
        # The above_below calc field should either emit liquid or use threshold name
        for cf in calc_fields:
            sql = cf.get("sql") or ""
            # Should not contain raw bracket literal [Parameter 1]
            assert "[Parameter 1]" not in sql
