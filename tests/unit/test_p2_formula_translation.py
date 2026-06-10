"""RED tests for P2: expanded formula translation (tasks 5.1-7.5)."""
from __future__ import annotations


# ---------------------------------------------------------------------------
# Section 5: IIF and CASE/WHEN translation
# ---------------------------------------------------------------------------

class TestIIFTranslation:
    """Tasks 5.1-5.2: IIF → CASE WHEN."""

    def test_simple_iif_two_branches(self):
        """5.1: IIF([Sales] > 0, "Yes", "No") → CASE WHEN ... END."""
        from tableau_migrate.calculations.translator import translate_formula
        result = translate_formula('IIF([Sales] > 0, "Yes", "No")')
        assert result.status == "supported"
        sql = result.sql_candidate
        assert sql is not None
        assert "CASE WHEN" in sql.upper()
        assert "sales" in sql.lower()
        assert "'Yes'" in sql or '"Yes"' in sql
        assert "'No'" in sql or '"No"' in sql

    def test_iif_produces_correct_sql(self):
        """5.1: exact expected SQL for simple IIF."""
        from tableau_migrate.calculations.translator import translate_formula
        result = translate_formula('IIF([Sales] > 0, "Yes", "No")')
        assert result.sql_candidate == (
            "CASE WHEN sales > 0 THEN 'Yes' ELSE 'No' END"
        )

    def test_iif_with_null_value_parameter(self):
        """5.2: IIF with 4 args → null-guard branch."""
        from tableau_migrate.calculations.translator import translate_formula
        result = translate_formula('IIF([Status] = "Active", 1, 0, -1)')
        assert result.status == "supported"
        sql = result.sql_candidate
        assert sql is not None
        assert "IS NULL" in sql.upper()
        assert "-1" in sql

    def test_iif_null_value_exact_sql(self):
        """5.2: exact SQL for IIF with null_value."""
        from tableau_migrate.calculations.translator import translate_formula
        result = translate_formula('IIF([Status] = "Active", 1, 0, -1)')
        assert result.sql_candidate == (
            "CASE WHEN status IS NULL THEN -1 "
            "WHEN status = 'Active' THEN 1 ELSE 0 END"
        )


class TestCaseWhenTranslation:
    """Tasks 5.3-5.4: CASE [field] WHEN ... END."""

    def test_case_with_multiple_branches_and_else(self):
        """5.3: CASE [Region] WHEN "East" THEN 1 WHEN "West" THEN 2 ELSE 0."""
        from tableau_migrate.calculations.translator import translate_formula
        formula = (
            'CASE [Region] WHEN "East" THEN 1 WHEN "West" THEN 2 ELSE 0 END'
        )
        result = translate_formula(formula)
        assert result.status == "supported"
        sql = result.sql_candidate
        assert sql is not None
        assert sql == (
            "CASE region WHEN 'East' THEN 1 WHEN 'West' THEN 2 ELSE 0 END"
        )

    def test_case_without_else(self):
        """5.4: CASE without ELSE clause."""
        from tableau_migrate.calculations.translator import translate_formula
        formula = (
            'CASE [Status] WHEN "Active" THEN 1 WHEN "Inactive" THEN 0 END'
        )
        result = translate_formula(formula)
        assert result.status == "supported"
        sql = result.sql_candidate
        assert sql == (
            "CASE status WHEN 'Active' THEN 1 WHEN 'Inactive' THEN 0 END"
        )


# ---------------------------------------------------------------------------
# Section 6: Date function translation
# ---------------------------------------------------------------------------

class TestDateFunctionTranslation:
    """Tasks 6.1-6.3: DATEADD, DATEDIFF."""

    def test_dateadd_translates(self):
        """6.1: DATEADD('month', 1, [Order Date]) → SQL DATEADD."""
        from tableau_migrate.calculations.translator import translate_formula
        result = translate_formula("DATEADD('month', 1, [Order Date])")
        assert result.status == "supported"
        sql = result.sql_candidate
        assert sql is not None
        assert "DATEADD" in sql.upper()
        assert "order_date" in sql.lower()
        assert "'month'" in sql

    def test_dateadd_exact_sql(self):
        """6.1: exact SQL for DATEADD."""
        from tableau_migrate.calculations.translator import translate_formula
        result = translate_formula("DATEADD('month', 1, [Order Date])")
        assert result.sql_candidate == "DATEADD('month', 1, order_date)"

    def test_datediff_translates(self):
        """6.2: DATEDIFF('day', [Order Date], [Ship Date]) → SQL DATEDIFF."""
        from tableau_migrate.calculations.translator import translate_formula
        result = translate_formula(
            "DATEDIFF('day', [Order Date], [Ship Date])"
        )
        assert result.status == "supported"
        sql = result.sql_candidate
        assert sql is not None
        assert "DATEDIFF" in sql.upper()
        assert "order_date" in sql.lower()
        assert "ship_date" in sql.lower()

    def test_datediff_exact_sql(self):
        """6.2: exact SQL for DATEDIFF uses _raw suffix for date fields."""
        from tableau_migrate.calculations.translator import translate_formula
        result = translate_formula(
            "DATEDIFF('day', [Order Date], [Ship Date])"
        )
        assert result.sql_candidate == (
            "DATEDIFF('day', order_date_raw, ship_date_raw)"
        )


# ---------------------------------------------------------------------------
# Section 7: String and math function translation
# ---------------------------------------------------------------------------

class TestContainsTranslation:
    """Task 7.1-7.2: CONTAINS → LIKE."""

    def test_contains_translates(self):
        """7.1: CONTAINS([Customer Name], "Corp") → LIKE '%Corp%'."""
        from tableau_migrate.calculations.translator import translate_formula
        result = translate_formula('CONTAINS([Customer Name], "Corp")')
        assert result.status == "supported"
        sql = result.sql_candidate
        assert sql is not None
        assert "LIKE" in sql.upper()
        assert "customer_name" in sql.lower()
        assert "%Corp%" in sql

    def test_contains_exact_sql(self):
        """7.1: exact SQL for CONTAINS."""
        from tableau_migrate.calculations.translator import translate_formula
        result = translate_formula('CONTAINS([Customer Name], "Corp")')
        assert result.sql_candidate == "customer_name LIKE '%Corp%'"


class TestLeftRightTranslation:
    """Tasks 7.2-7.3: LEFT, RIGHT."""

    def test_left_translates(self):
        """7.2: LEFT([Product Code], 3) → LEFT(product_code, 3)."""
        from tableau_migrate.calculations.translator import translate_formula
        result = translate_formula("LEFT([Product Code], 3)")
        assert result.status == "supported"
        assert result.sql_candidate == "LEFT(product_code, 3)"

    def test_right_translates(self):
        """7.3: RIGHT([SKU], 4) → RIGHT(sku, 4)."""
        from tableau_migrate.calculations.translator import translate_formula
        result = translate_formula("RIGHT([SKU], 4)")
        assert result.status == "supported"
        assert result.sql_candidate == "RIGHT(sku, 4)"


class TestRoundTranslation:
    """Task 7.4: ROUND."""

    def test_round_translates(self):
        """7.4: ROUND([Discount], 2) → ROUND(discount, 2)."""
        from tableau_migrate.calculations.translator import translate_formula
        result = translate_formula("ROUND([Discount], 2)")
        assert result.status == "supported"
        assert result.sql_candidate == "ROUND(discount, 2)"


class TestExistingTranslationsStillWork:
    """7.5: regression — all pre-existing translations still pass."""

    def test_agg_ratio_still_works(self):
        from tableau_migrate.calculations.translator import translate_formula
        r = translate_formula("SUM([Profit]) / SUM([Sales])")
        assert r.status == "supported"
        assert "NULLIF" in r.sql_candidate

    def test_if_then_else_still_works(self):
        from tableau_migrate.calculations.translator import translate_formula
        r = translate_formula('IF [Sales] > 0 THEN "Pos" ELSE "Neg" END')
        assert r.status == "supported"

    def test_string_concat_still_works(self):
        from tableau_migrate.calculations.translator import translate_formula
        r = translate_formula('[First Name] + " " + [Last Name]')
        assert r.status == "supported"

    def test_row_arithmetic_still_works(self):
        from tableau_migrate.calculations.translator import translate_formula
        r = translate_formula("[Sales] - [Cost]")
        assert r.status == "supported"
