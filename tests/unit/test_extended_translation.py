"""Tests for extended Tableau formula translation patterns.

Groups:
  1. ZN(AGG([field])) — wrapped null safety
  2. ZN, ISNULL, IFNULL — null-handling functions
  3. SUM, AVG, MIN, MAX, COUNT, COUNTD — simple aggregations
  4. UPPER, LOWER, TRIM, LEN, REPLACE — string functions
  5. TODAY, NOW, DATEPART — date constants and functions
  6. Regression tests for pre-existing patterns
"""
from tableau_migrate.calculations.translator import translate_formula


# ---------------------------------------------------------------------------
# 1. Wrapped null safety — ZN(AGG([field]))
# ---------------------------------------------------------------------------


def test_zn_sum_sales():
    result = translate_formula("ZN(SUM([Sales]))")
    assert result.status == "supported"
    assert result.sql_candidate == "COALESCE(SUM(sales), 0)"


def test_zn_avg_profit():
    result = translate_formula("ZN(AVG([Profit]))")
    assert result.status == "supported"
    assert result.sql_candidate == "COALESCE(AVG(profit), 0)"


def test_zn_countd_customer_id():
    result = translate_formula("ZN(COUNTD([Customer ID]))")
    assert result.status == "supported"
    assert result.sql_candidate == "COALESCE(COUNT(DISTINCT customer_id), 0)"


# ---------------------------------------------------------------------------
# 2. Null-handling functions — ZN, ISNULL, IFNULL
# ---------------------------------------------------------------------------


def test_zn_field_only():
    result = translate_formula("ZN([Discount])")
    assert result.status == "supported"
    assert result.sql_candidate == "COALESCE(discount, 0)"


def test_isnull_date():
    result = translate_formula("ISNULL([Ship Date])")
    assert result.status == "supported"
    assert result.sql_candidate == "ship_date IS NULL"


def test_ifnull_string_replacement():
    result = translate_formula('IFNULL([Preferred Name], "Unknown")')
    assert result.status == "supported"
    assert result.sql_candidate == "COALESCE(preferred_name, 'Unknown')"


def test_ifnull_numeric_replacement():
    result = translate_formula("IFNULL([Discount], 0)")
    assert result.status == "supported"
    assert result.sql_candidate == "COALESCE(discount, 0)"


def test_ifnull_field_replacement():
    result = translate_formula("IFNULL([Preferred Name], [Legal Name])")
    assert result.status == "supported"
    assert result.sql_candidate == "COALESCE(preferred_name, legal_name)"


# ---------------------------------------------------------------------------
# 3. Simple aggregations — SUM, AVG, MIN, MAX, COUNT, COUNTD
# ---------------------------------------------------------------------------


def test_sum_sales():
    result = translate_formula("SUM([Sales])")
    assert result.status == "supported"
    assert result.sql_candidate == "SUM(sales)"


def test_avg_profit_margin():
    result = translate_formula("AVG([Profit Margin])")
    assert result.status == "supported"
    assert result.sql_candidate == "AVG(profit_margin)"


def test_countd_customer_id():
    result = translate_formula("COUNTD([Customer ID])")
    assert result.status == "supported"
    assert result.sql_candidate == "COUNT(DISTINCT customer_id)"


def test_min_order_date():
    result = translate_formula("MIN([Order Date])")
    assert result.status == "supported"
    assert result.sql_candidate == "MIN(order_date)"


def test_max_discount():
    result = translate_formula("MAX([Discount])")
    assert result.status == "supported"
    assert result.sql_candidate == "MAX(discount)"


def test_count_order_id():
    result = translate_formula("COUNT([Order ID])")
    assert result.status == "supported"
    assert result.sql_candidate == "COUNT(order_id)"


# ---------------------------------------------------------------------------
# 4. String functions — UPPER, LOWER, TRIM, LEN, REPLACE
# ---------------------------------------------------------------------------


def test_upper_customer_name():
    result = translate_formula("UPPER([Customer Name])")
    assert result.status == "supported"
    assert result.sql_candidate == "UPPER(customer_name)"


def test_lower_category():
    result = translate_formula("LOWER([Category])")
    assert result.status == "supported"
    assert result.sql_candidate == "LOWER(category)"


def test_trim_product_name():
    result = translate_formula("TRIM([Product Name])")
    assert result.status == "supported"
    assert result.sql_candidate == "TRIM(product_name)"


def test_len_maps_to_length():
    result = translate_formula("LEN([Description])")
    assert result.status == "supported"
    assert result.sql_candidate == "LENGTH(description)"


def test_replace_with_string_literals():
    result = translate_formula('REPLACE([Status], "Pending", "In Progress")')
    assert result.status == "supported"
    assert result.sql_candidate == "REPLACE(status, 'Pending', 'In Progress')"


# ---------------------------------------------------------------------------
# 5. Date constants and functions — TODAY, NOW, DATEPART
# ---------------------------------------------------------------------------


def test_today_translates_to_current_date():
    result = translate_formula("TODAY()")
    assert result.status == "supported"
    assert result.sql_candidate == "CURRENT_DATE()"


def test_now_translates_to_current_timestamp():
    result = translate_formula("NOW()")
    assert result.status == "supported"
    assert result.sql_candidate == "CURRENT_TIMESTAMP()"


def test_datepart_year():
    result = translate_formula("DATEPART('year', [Order Date])")
    assert result.status == "supported"
    assert result.sql_candidate == "EXTRACT(YEAR FROM order_date)"


def test_datepart_month():
    result = translate_formula("DATEPART('month', [Ship Date])")
    assert result.status == "supported"
    assert result.sql_candidate == "EXTRACT(MONTH FROM ship_date)"


def test_datepart_unknown_part_falls_through():
    result = translate_formula("DATEPART('iso_week', [Date])")
    assert result.status == "needs_human_review"


# ---------------------------------------------------------------------------
# 6. Regression tests — pre-existing patterns must not change
# ---------------------------------------------------------------------------


def test_regression_aggregate_ratio():
    result = translate_formula("SUM([Profit]) / SUM([Sales])")
    assert result.status == "supported"
    assert result.sql_candidate == "SUM(profit) / NULLIF(SUM(sales), 0)"


def test_regression_if_then_else():
    result = translate_formula('IF [Sales] > 0 THEN "Pos" ELSE "Neg" END')
    assert result.status == "supported"
    assert result.sql_candidate == "CASE WHEN sales > 0 THEN 'Pos' ELSE 'Neg' END"


def test_regression_iif():
    result = translate_formula(
        "IIF([Discount] > 0, \"Discounted\", \"Full Price\")"
    )
    assert result.status == "supported"
    assert "CASE WHEN" in result.sql_candidate
    assert "Discounted" in result.sql_candidate


def test_regression_case_when():
    result = translate_formula(
        "CASE [Region] WHEN \"East\" THEN \"E\" WHEN \"West\" THEN \"W\" END"
    )
    assert result.status == "supported"
    assert "CASE region" in result.sql_candidate
    assert "WHEN 'East' THEN 'E'" in result.sql_candidate


def test_regression_string_concat():
    result = translate_formula('[First Name] + " " + [Last Name]')
    assert result.status == "supported"
    assert result.sql_candidate == 'CONCAT(first_name, " ", last_name)'


def test_regression_row_arithmetic():
    result = translate_formula("[Sales] * [Discount]")
    assert result.status == "supported"
    assert result.sql_candidate == "sales * discount"
