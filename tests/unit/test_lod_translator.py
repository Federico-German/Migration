"""Tests for calculations/lod_translator.py — deterministic FIXED LOD parser."""
from __future__ import annotations

import pytest


# ---------------------------------------------------------------------------
# 1.1  parse_simple_fixed_lod()
# ---------------------------------------------------------------------------


class TestParseSimpleFixedLod:
    """Spec: Parse simple FIXED LOD formulas deterministically."""

    def _parse(self, formula: str):
        from tableau_migrate.calculations.lod_translator import parse_simple_fixed_lod
        return parse_simple_fixed_lod(formula)

    def test_single_dimension_parsed(self):
        result = self._parse("{FIXED [Customer ID] : SUM([Sales])}")
        assert result is not None
        assert result.dimensions == ["customer_id"]
        assert result.aggregate_fn == "SUM"
        assert result.measure == "sales"
        assert result.raw_dimensions == ["Customer ID"]
        assert result.raw_measure == "Sales"

    def test_multi_dimension_parsed(self):
        result = self._parse("{FIXED [Region], [Category] : AVG([Profit])}")
        assert result is not None
        assert result.dimensions == ["region", "category"]
        assert result.aggregate_fn == "AVG"
        assert result.raw_dimensions == ["Region", "Category"]

    def test_countd_aggregate_recognized(self):
        result = self._parse("{FIXED [Product ID] : COUNTD([Order ID])}")
        assert result is not None
        assert result.aggregate_fn == "COUNTD"

    def test_whitespace_variations_tolerated(self):
        result = self._parse("{ FIXED  [Customer ID]  :  SUM( [Sales] ) }")
        assert result is not None
        assert result.dimensions == ["customer_id"]
        assert result.aggregate_fn == "SUM"
        assert result.measure == "sales"

    def test_embedded_lod_returns_none(self):
        result = self._parse("SUM([Sales]) / {FIXED [Region] : SUM([Sales])}")
        assert result is None

    def test_include_lod_returns_none(self):
        result = self._parse("{INCLUDE [Order ID] : SUM([Sales])}")
        assert result is None

    def test_exclude_lod_returns_none(self):
        result = self._parse("{EXCLUDE [Category] : AVG([Discount])}")
        assert result is None

    def test_nested_fixed_lod_returns_none(self):
        result = self._parse(
            "{FIXED [Category] : AVG({FIXED [Product] : SUM([Sales])})}"
        )
        assert result is None

    @pytest.mark.parametrize("agg_fn", ["SUM", "AVG", "MIN", "MAX", "COUNT", "COUNTD"])
    def test_all_supported_aggregate_functions(self, agg_fn):
        formula = f"{{FIXED [Customer ID] : {agg_fn}([Sales])}}"
        result = self._parse(formula)
        assert result is not None
        assert result.aggregate_fn == agg_fn.upper()

    def test_case_insensitive_fixed_keyword(self):
        result = self._parse("{fixed [Customer ID] : sum([Sales])}")
        assert result is not None
        assert result.aggregate_fn == "SUM"

    def test_three_dimensions_parsed(self):
        result = self._parse("{FIXED [Region], [Category], [Sub-Category] : SUM([Sales])}")
        assert result is not None
        assert len(result.dimensions) == 3
        assert "region" in result.dimensions

    def test_field_with_spaces_in_brackets(self):
        result = self._parse("{FIXED [Customer Name] : SUM([Total Profit])}")
        assert result is not None
        assert result.dimensions == ["customer_name"]
        assert result.measure == "total_profit"

    def test_non_lod_formula_returns_none(self):
        assert self._parse("SUM([Sales]) / SUM([Profit])") is None

    def test_table_calc_returns_none(self):
        assert self._parse("RUNNING_TOTAL(SUM([Sales]))") is None


# ---------------------------------------------------------------------------
# 1.2  generate_lod_sql()
# ---------------------------------------------------------------------------


class TestGenerateLodSql:
    """Spec: Generate derived-table SQL from parsed FIXED LOD."""

    def _sql(self, formula: str, parent_view: str = "orders") -> str:
        from tableau_migrate.calculations.lod_translator import (
            parse_simple_fixed_lod,
            generate_lod_sql,
        )
        parsed = parse_simple_fixed_lod(formula)
        assert parsed is not None, f"Formula did not parse: {formula}"
        return generate_lod_sql(parsed, parent_view)

    def test_single_dimension_sql(self):
        sql = self._sql("{FIXED [Customer ID] : SUM([Sales])}", "orders")
        assert "customer_id" in sql
        assert "SUM(sales)" in sql
        assert "total_sales" in sql
        assert "${orders.SQL_TABLE_NAME}" in sql
        assert "GROUP BY 1" in sql

    def test_multi_dimension_sql(self):
        sql = self._sql("{FIXED [Region], [Category] : AVG([Profit])}", "orders")
        assert "region" in sql
        assert "category" in sql
        assert "AVG(profit)" in sql
        assert "avg_profit" in sql
        assert "GROUP BY 1, 2" in sql

    def test_countd_maps_to_count_distinct(self):
        sql = self._sql("{FIXED [Product ID] : COUNTD([Order ID])}")
        assert "COUNT(DISTINCT order_id)" in sql
        assert "unique_order_id" in sql

    def test_sum_alias_is_total(self):
        sql = self._sql("{FIXED [Customer ID] : SUM([Sales])}")
        assert "total_sales" in sql

    def test_avg_alias_is_avg(self):
        sql = self._sql("{FIXED [Customer ID] : AVG([Profit])}")
        assert "avg_profit" in sql

    def test_min_alias_is_min(self):
        sql = self._sql("{FIXED [Customer ID] : MIN([Discount])}")
        assert "min_discount" in sql

    def test_max_alias_is_max(self):
        sql = self._sql("{FIXED [Customer ID] : MAX([Sales])}")
        assert "max_sales" in sql

    def test_count_alias_is_count(self):
        sql = self._sql("{FIXED [Customer ID] : COUNT([Order ID])}")
        assert "count_order_id" in sql

    def test_parent_view_in_from_clause(self):
        sql = self._sql("{FIXED [Customer ID] : SUM([Sales])}", "superstore_orders")
        assert "${superstore_orders.SQL_TABLE_NAME}" in sql

    def test_three_dim_group_by(self):
        sql = self._sql("{FIXED [Region], [Category], [Sub-Category] : SUM([Sales])}")
        assert "GROUP BY 1, 2, 3" in sql


# ---------------------------------------------------------------------------
# 1.3  generate_lod_view_name()
# ---------------------------------------------------------------------------


class TestGenerateLodViewName:
    """Spec: Generate derived-table view name from LOD components."""

    def _name(self, formula: str, parent_view: str = "orders") -> str:
        from tableau_migrate.calculations.lod_translator import (
            parse_simple_fixed_lod,
            generate_lod_view_name,
        )
        parsed = parse_simple_fixed_lod(formula)
        assert parsed is not None
        return generate_lod_view_name(parent_view, parsed)

    def test_single_dim_view_name(self):
        name = self._name("{FIXED [Customer ID] : SUM([Sales])}", "orders")
        assert name == "orders_customer_id_total_sales"

    def test_multi_dim_view_name(self):
        name = self._name("{FIXED [Region], [Category] : AVG([Profit])}", "orders")
        assert name == "orders_region_category_avg_profit"

    def test_parent_view_prefix(self):
        name = self._name("{FIXED [Customer ID] : SUM([Sales])}", "superstore")
        assert name.startswith("superstore_")

    def test_countd_uses_unique_prefix(self):
        name = self._name("{FIXED [Customer ID] : COUNTD([Order ID])}", "orders")
        assert "unique_order_id" in name

    def test_view_name_is_snake_case(self):
        import re
        name = self._name("{FIXED [Customer Name] : SUM([Total Sales])}", "orders")
        assert re.match(r"^[a-z][a-z0-9_]*$", name), f"Not snake_case: {name}"
