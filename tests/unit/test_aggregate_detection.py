"""RED tests for aggregate-in-dimension detection (tasks 1.1, 2.1, 2.2, 3.1, 4.1, 5.1)."""
from __future__ import annotations


# ---------------------------------------------------------------------------
# 1.1 — _has_aggregate_function helper
# ---------------------------------------------------------------------------


class TestHasAggregateFunction:
    """Task 1.1: _has_aggregate_function detects SQL aggregate calls."""

    def test_sum_detected(self):
        from tableau_migrate.lookml.agg_utils import _has_aggregate_function
        assert _has_aggregate_function("SUM(profit)") is True

    def test_count_detected(self):
        from tableau_migrate.lookml.agg_utils import _has_aggregate_function
        assert _has_aggregate_function("COUNT(customer_id)") is True

    def test_avg_detected(self):
        from tableau_migrate.lookml.agg_utils import _has_aggregate_function
        assert _has_aggregate_function("AVG(price)") is True

    def test_min_detected(self):
        from tableau_migrate.lookml.agg_utils import _has_aggregate_function
        assert _has_aggregate_function("MIN(order_date)") is True

    def test_max_detected(self):
        from tableau_migrate.lookml.agg_utils import _has_aggregate_function
        assert _has_aggregate_function("MAX(quantity)") is True

    def test_count_distinct_detected(self):
        from tableau_migrate.lookml.agg_utils import _has_aggregate_function
        assert _has_aggregate_function("COUNT_DISTINCT(customer_id)") is True

    def test_case_insensitive(self):
        from tableau_migrate.lookml.agg_utils import _has_aggregate_function
        assert _has_aggregate_function("sum(profit)") is True

    def test_nested_aggregates_detected(self):
        from tableau_migrate.lookml.agg_utils import _has_aggregate_function
        assert _has_aggregate_function(
            "SUM(profit) / NULLIF(SUM(sales), 0)") is True

    def test_bare_column_name_summary_not_matched(self):
        from tableau_migrate.lookml.agg_utils import _has_aggregate_function
        assert _has_aggregate_function("summary") is False

    def test_bare_column_name_count_road_not_matched(self):
        from tableau_migrate.lookml.agg_utils import _has_aggregate_function
        assert _has_aggregate_function("count_road") is False

    def test_no_aggregate_plain_sql(self):
        from tableau_migrate.lookml.agg_utils import _has_aggregate_function
        assert _has_aggregate_function("profit / quantity") is False

    def test_none_sql_returns_false(self):
        from tableau_migrate.lookml.agg_utils import _has_aggregate_function
        assert _has_aggregate_function(None) is False

    def test_empty_string_returns_false(self):
        from tableau_migrate.lookml.agg_utils import _has_aggregate_function
        assert _has_aggregate_function("") is False

    def test_aggregate_with_space_before_paren(self):
        from tableau_migrate.lookml.agg_utils import _has_aggregate_function
        assert _has_aggregate_function("SUM (profit)") is True


# ---------------------------------------------------------------------------
# 2.1 — Renderer: dimension with SUM → measure block
# ---------------------------------------------------------------------------


class TestRendererAggDimensionToMeasure:
    """Task 2.1: dimension-role field with aggregate SQL emits measure."""

    def test_dimension_with_sum_becomes_measure(self):
        from tableau_migrate.semantic.models import (
            NormalizedField, NormalizedDatasource,
        )
        from tableau_migrate.lookml.renderer import render_view

        field = NormalizedField(
            id="f1", name="profit_ratio", label="Profit Ratio",
            datatype="real", role="dimension",
            formula="SUM([Profit]) / SUM([Sales])",
            referenced_fields=["[Profit]", "[Sales]"],
        )
        ds = NormalizedDatasource(
            id="ds1", name="test_ds", label="Test",
            fields=[field],
        )
        artifact = render_view(ds)
        assert "measure: profit_ratio" in artifact.content
        assert "dimension: profit_ratio" not in artifact.content

    def test_dimension_with_sum_ratio_becomes_measure(self):
        from tableau_migrate.semantic.models import (
            NormalizedField, NormalizedDatasource,
        )
        from tableau_migrate.lookml.renderer import render_view

        field = NormalizedField(
            id="f1", name="cost_ratio", label="Cost Ratio",
            datatype="real", role="dimension",
            formula="SUM([Cost]) / SUM([Revenue])",
            referenced_fields=["[Cost]", "[Revenue]"],
        )
        ds = NormalizedDatasource(
            id="ds1", name="test_ds", label="Test",
            fields=[field],
        )
        artifact = render_view(ds)
        assert "measure: cost_ratio" in artifact.content
        assert "dimension: cost_ratio" not in artifact.content


# ---------------------------------------------------------------------------
# 2.2 — Renderer: dimension without aggregates stays dimension
# ---------------------------------------------------------------------------


class TestRendererNonAggDimensionStays:
    """Task 2.2: dimension-role field without aggregates stays dimension."""

    def test_dimension_without_aggregates_stays_dimension(self):
        from tableau_migrate.semantic.models import (
            NormalizedField, NormalizedDatasource,
        )
        from tableau_migrate.lookml.renderer import render_view

        field = NormalizedField(
            id="f1", name="profit_per_unit",
            label="Profit Per Unit",
            datatype="real", role="dimension",
            formula="[Profit] / [Quantity]",
            referenced_fields=["[Profit]", "[Quantity]"],
        )
        ds = NormalizedDatasource(
            id="ds1", name="test_ds", label="Test",
            fields=[field],
        )
        artifact = render_view(ds)
        assert "dimension: profit_per_unit" in artifact.content
        assert "measure: profit_per_unit" not in artifact.content

    def test_measure_with_aggregates_stays_measure(self):
        from tableau_migrate.semantic.models import (
            NormalizedField, NormalizedDatasource,
        )
        from tableau_migrate.lookml.renderer import render_view

        field = NormalizedField(
            id="f1", name="margin_ratio",
            label="Margin Ratio",
            datatype="real", role="measure",
            formula="SUM([Margin]) / SUM([Revenue])",
            referenced_fields=["[Margin]", "[Revenue]"],
        )
        ds = NormalizedDatasource(
            id="ds1", name="test_ds", label="Test",
            fields=[field],
        )
        artifact = render_view(ds)
        assert "measure: margin_ratio" in artifact.content


# ---------------------------------------------------------------------------
# 3.1 — Baseline: calculated_dimension with SUM → measure
# ---------------------------------------------------------------------------


def _make_normalized_ds(raw_dict):
    """Normalize a raw datasource dict to NormalizedDatasource."""
    from tableau_migrate.inventory.models import WorkbookInventory
    from tableau_migrate.semantic.normalize import normalize_inventory
    wb = WorkbookInventory.model_validate({
        "workbook_name": "test",
        "datasources": [raw_dict],
    })
    return normalize_inventory(wb).datasources[0]


def _ds_with_calc_dimension_aggregate():
    """Datasource with a calculated_dimension whose SQL has SUM."""
    return _make_normalized_ds({
        "name": "TestDS",
        "caption": "Test Data Source",
        "connection_class": "postgres",
        "fields": [],
        "calculated_fields": [{
            "name": "[Profit Ratio]",
            "formula": "SUM([Profit]) / SUM([Sales])",
            "datatype": "real",
            "role": "dimension",
            "referenced_fields": ["[Profit]", "[Sales]"],
        }],
    })


class TestBaselineAggDimensionOverride:
    """Task 3.1: baseline overrides dimension→measure for aggregate SQL."""

    def test_aggregate_dimension_becomes_measure(self):
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )
        ds = _ds_with_calc_dimension_aggregate()
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        assert f["lookml_type"] == "measure"

    def test_aggregate_dimension_has_measure_type_number(self):
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )
        ds = _ds_with_calc_dimension_aggregate()
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        assert f["measure_type"] == "number"

    def test_non_aggregate_dimension_stays_dimension(self):
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )
        ds = _make_normalized_ds({
            "name": "TestDS",
            "caption": "Test",
            "connection_class": "postgres",
            "fields": [],
            "calculated_fields": [{
                "name": "[Margin Per Unit]",
                "formula": "[Profit] / [Quantity]",
                "datatype": "real",
                "role": "dimension",
                "referenced_fields": [
                    "[Profit]", "[Quantity]",
                ],
            }],
        })
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        assert f["lookml_type"] == "dimension"


# ---------------------------------------------------------------------------
# 4.1 — Validation: check_no_aggregates_in_dimensions
# ---------------------------------------------------------------------------

_DIM_WITH_SUM = (
    "view: sales {\n"
    "  sql_table_name: sales ;;\n"
    "  dimension: profit_ratio {\n"
    "    label: \"Profit Ratio\"\n"
    "    type: number\n"
    "    sql: SUM(profit) / NULLIF(SUM(sales), 0) ;;\n"
    "  }\n"
    "}\n"
)

_MEASURE_WITH_SUM = (
    "view: sales {\n"
    "  sql_table_name: sales ;;\n"
    "  measure: profit_ratio {\n"
    "    label: \"Profit Ratio\"\n"
    "    type: number\n"
    "    sql: SUM(profit) / NULLIF(SUM(sales), 0) ;;\n"
    "  }\n"
    "}\n"
)

_DIM_NO_AGG = (
    "view: sales {\n"
    "  sql_table_name: sales ;;\n"
    "  dimension: category {\n"
    "    label: \"Category\"\n"
    "    type: string\n"
    "    sql: ${TABLE}.category ;;\n"
    "  }\n"
    "}\n"
)


class TestCheckNoAggregatesInDimensions:
    """Task 4.1: check_no_aggregates_in_dimensions validation."""

    def test_dimension_with_sum_fails(self, tmp_path):
        from tableau_migrate.validation.checks import (
            check_no_aggregates_in_dimensions,
        )
        views = tmp_path / "lookml" / "views"
        views.mkdir(parents=True)
        (views / "sales.view.lkml").write_text(_DIM_WITH_SUM)

        results = check_no_aggregates_in_dimensions(tmp_path)
        assert any(r.status == "fail" for r in results)
        assert any(
            "profit_ratio" in r.details for r in results
        )

    def test_measure_with_sum_passes(self, tmp_path):
        from tableau_migrate.validation.checks import (
            check_no_aggregates_in_dimensions,
        )
        views = tmp_path / "lookml" / "views"
        views.mkdir(parents=True)
        (views / "sales.view.lkml").write_text(_MEASURE_WITH_SUM)

        results = check_no_aggregates_in_dimensions(tmp_path)
        failing = [r for r in results if r.status == "fail"]
        assert len(failing) == 0

    def test_dimension_without_aggregates_passes(self, tmp_path):
        from tableau_migrate.validation.checks import (
            check_no_aggregates_in_dimensions,
        )
        views = tmp_path / "lookml" / "views"
        views.mkdir(parents=True)
        (views / "sales.view.lkml").write_text(_DIM_NO_AGG)

        results = check_no_aggregates_in_dimensions(tmp_path)
        failing = [r for r in results if r.status == "fail"]
        assert len(failing) == 0


# ---------------------------------------------------------------------------
# 4.3 — Validation runner includes aggregate check
# ---------------------------------------------------------------------------


class TestValidationRunnerAggregateCheck:
    """Task 4.3: run_validation calls check_no_aggregates_in_dimensions."""

    def test_runner_catches_aggregate_in_dimension(self, tmp_path):
        from tableau_migrate.validation.runner import run_validation

        # Minimal complete output
        (tmp_path / "reports").mkdir(parents=True)
        (tmp_path / "lookml" / "views").mkdir(parents=True)
        (tmp_path / "lookml" / "models").mkdir(parents=True)
        for fname in [
            "reports/migration_report.md",
            "reports/decision_log.md",
            "reports/field_mapping.csv",
            "reports/unsupported_features.md",
            "reports/warnings.md",
        ]:
            (tmp_path / fname).write_text("# placeholder\n")

        import json
        (tmp_path / "semantic_graph.json").write_text(
            json.dumps({"nodes": [], "edges": []})
        )
        (tmp_path / "inventory.json").write_text(
            json.dumps({"workbook_name": "test"})
        )
        (tmp_path / "normalized_semantic_model.json").write_text(
            json.dumps({"id": "wb", "datasources": []})
        )
        (tmp_path / "lookml" / "models" / "m.model.lkml").write_text(
            "connection: \"test\"\n"
        )
        (tmp_path / "lookml" / "views" / "s.view.lkml").write_text(
            _DIM_WITH_SUM
        )

        result = run_validation(tmp_path)
        assert not result.passed
        assert any(
            "aggregate" in r.details.lower()
            and r.status == "fail"
            for r in result.checks
        )


# ---------------------------------------------------------------------------
# 5.1 — Agent validator: aggregate in dimension block
# ---------------------------------------------------------------------------

_DIM_WITH_FIELD_REF_AGG = (
    "view: sales {\n"
    "  sql_table_name: sales ;;\n"
    "  dimension: team_label {\n"
    "    type: string\n"
    "    sql: CASE WHEN COUNT_DISTINCT(${name_user}) = 1 "
    "THEN CONCAT(${name_user}, \"'s team\") "
    "ELSE \"All teams\" END ;;\n"
    "    label: \"Team Label\"\n"
    "  }\n"
    "}"
)

_VALID_DIM_SUM_CONTENT = (
    "view: sales {\n"
    "  sql_table_name: sales ;;\n"
    "  dimension: profit_ratio {\n"
    "    type: number\n"
    "    sql: SUM(profit) / NULLIF(SUM(sales), 0) ;;\n"
    "  }\n"
    "}"
)

_VALID_MEASURE_SUM_CONTENT = (
    "view: sales {\n"
    "  sql_table_name: sales ;;\n"
    "  measure: profit_ratio {\n"
    "    type: number\n"
    "    sql: SUM(profit) / NULLIF(SUM(sales), 0) ;;\n"
    "  }\n"
    "}"
)

_VALID_DIM_NO_AGG_CONTENT = (
    "view: sales {\n"
    "  sql_table_name: sales ;;\n"
    "  dimension: category {\n"
    "    type: string\n"
    "    sql: ${TABLE}.category ;;\n"
    "  }\n"
    "}"
)


class TestValidateLookmlSyntaxAggregates:
    """Task 5.1: validate_lookml_syntax detects aggregates in dims."""

    def test_dimension_with_sum_has_error(self):
        from tableau_migrate.agent.tools import (
            validate_lookml_syntax,
        )
        result = validate_lookml_syntax(_VALID_DIM_SUM_CONTENT)
        assert result["valid"] is False
        assert any(
            "aggregate" in e.lower() or "SUM" in e
            for e in result["errors"]
        )

    def test_measure_with_sum_no_error(self):
        from tableau_migrate.agent.tools import (
            validate_lookml_syntax,
        )
        result = validate_lookml_syntax(
            _VALID_MEASURE_SUM_CONTENT
        )
        assert result["valid"] is True

    def test_dimension_without_aggregates_no_error(self):
        from tableau_migrate.agent.tools import (
            validate_lookml_syntax,
        )
        result = validate_lookml_syntax(
            _VALID_DIM_NO_AGG_CONTENT
        )
        assert result["valid"] is True

    def test_dimension_with_field_ref_and_aggregate_has_error(self):
        """Regression: ${field} braces must not break dimension block parsing."""
        from tableau_migrate.agent.tools import (
            validate_lookml_syntax,
        )
        result = validate_lookml_syntax(_DIM_WITH_FIELD_REF_AGG)
        assert result["valid"] is False
        assert any(
            "COUNT_DISTINCT" in e and "team_label" in e
            for e in result["errors"]
        )


class TestCheckNoAggregatesWithFieldRefs:
    """Regression: ${field} refs must not break dimension block extraction."""

    def test_dimension_with_field_ref_aggregate_fails(self, tmp_path):
        from tableau_migrate.validation.checks import (
            check_no_aggregates_in_dimensions,
        )
        views = tmp_path / "lookml" / "views"
        views.mkdir(parents=True)
        (views / "sales.view.lkml").write_text(_DIM_WITH_FIELD_REF_AGG)

        results = check_no_aggregates_in_dimensions(tmp_path)
        assert any(r.status == "fail" for r in results)
        assert any(
            "team_label" in r.details for r in results
        )
