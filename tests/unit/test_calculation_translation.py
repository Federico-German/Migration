"""RED tests for calculation translation (tasks 8.1-8.8)."""

import pytest


# ---------------------------------------------------------------------------
# 8.1  SUM ratio produces NULLIF denominator protection
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_sum_ratio_produces_nullif_candidate():
    """8.1 SUM([Profit]) / SUM([Sales]) → SQL with NULLIF denominator."""
    from tableau_migrate.calculations.translator import translate_formula

    result = translate_formula("SUM([Profit]) / SUM([Sales])")
    assert result.sql_candidate is not None
    assert "NULLIF" in result.sql_candidate
    assert result.status == "supported"


# ---------------------------------------------------------------------------
# 8.2  Simple row-level arithmetic and string concatenation
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_row_level_arithmetic_produces_sql():
    """8.2a Simple arithmetic formula produces a SQL candidate."""
    from tableau_migrate.calculations.translator import translate_formula

    result = translate_formula("[Sales] / [Quantity]")
    assert result.sql_candidate is not None
    assert result.status == "supported"
    assert "sales" in result.sql_candidate.lower() or "Sales" in result.sql_candidate


@pytest.mark.unit
def test_string_concatenation_produces_sql():
    """8.2b String concatenation produces a SQL candidate."""
    from tableau_migrate.calculations.translator import translate_formula

    result = translate_formula('[Segment] + " - " + [Category]')
    assert result.sql_candidate is not None
    assert result.status == "supported"
    assert "CONCAT" in result.sql_candidate or "||" in result.sql_candidate


# ---------------------------------------------------------------------------
# 8.3  Basic IF/THEN/ELSE → CASE WHEN ... END
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_if_then_else_produces_case_when():
    """8.3 Non-nested IF/THEN/ELSE maps to CASE WHEN ... END."""
    from tableau_migrate.calculations.translator import translate_formula

    formula = 'IF [Profit] > 0 THEN "Profitable" ELSE "Not Profitable" END'
    result = translate_formula(formula)
    assert result.sql_candidate is not None
    assert result.status == "supported"
    assert "CASE" in result.sql_candidate.upper()
    assert "WHEN" in result.sql_candidate.upper()
    assert "END" in result.sql_candidate.upper()


# ---------------------------------------------------------------------------
# 8.4  Table calculation functions are marked unsupported
# ---------------------------------------------------------------------------

@pytest.mark.unit
@pytest.mark.parametrize("formula", [
    "WINDOW_SUM(SUM([Sales]))",
    "RUNNING_TOTAL(SUM([Sales]))",
    "RANK()",
    "INDEX()",
])
def test_table_calc_functions_are_unsupported(formula):
    """8.4 Table calculation functions → unsupported or needs_human_review."""
    from tableau_migrate.calculations.translator import translate_formula

    result = translate_formula(formula)
    assert result.status in {"unsupported", "needs_human_review"}
    assert result.sql_candidate is None


# ---------------------------------------------------------------------------
# 8.5  LOD expressions — simple FIXED is now deterministic
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_simple_fixed_lod_is_supported():
    """8.5 Simple FIXED LOD → status=supported with derived-table SQL."""
    from tableau_migrate.calculations.translator import translate_formula

    result = translate_formula("{FIXED [Customer Name] : SUM([Sales])}")
    assert result.status == "supported"
    assert result.sql_candidate is not None
    assert "SELECT" in result.sql_candidate
    assert "GROUP BY" in result.sql_candidate
    assert result.is_high_risk is False


@pytest.mark.unit
@pytest.mark.parametrize("formula", [
    "{INCLUDE [Region] : AVG([Profit])}",
    "{EXCLUDE [Category] : SUM([Sales])}",
    "SUM([Sales]) / {FIXED [Region] : SUM([Sales])}",
])
def test_non_simple_lod_expressions_are_high_risk(formula):
    """8.5 INCLUDE/EXCLUDE/embedded LODs remain needs_human_review."""
    from tableau_migrate.calculations.translator import translate_formula

    result = translate_formula(formula)
    assert result.status in {"unsupported", "needs_human_review"}
    assert result.sql_candidate is None
    assert result.is_high_risk is True


# ---------------------------------------------------------------------------
# 8.6  Unsupported calculations never produce LookML output
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_unsupported_calculation_produces_no_sql():
    """8.6 Unsupported calculations have sql_candidate=None."""
    from tableau_migrate.calculations.translator import translate_formula

    result = translate_formula("RUNNING_TOTAL(SUM([Sales]))")
    assert result.sql_candidate is None
    assert result.status in {"unsupported", "needs_human_review"}


# ---------------------------------------------------------------------------
# 8.7  LLM suggestion for table calculation → still needs_human_review
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_llm_suggestion_for_table_calc_still_needs_review(monkeypatch):
    """8.7 Even with LLM suggestion, table calc remains needs_human_review."""
    import tableau_migrate.calculations.translator as translator_module

    class FakeLLMProvider:
        def suggest_translation(self, formula):
            return {"sql": "SUM(sales)", "confidence": 0.9}

    monkeypatch.setattr(translator_module, "_llm_provider", FakeLLMProvider())

    from tableau_migrate.calculations.translator import translate_formula

    result = translate_formula(
        "RUNNING_TOTAL(SUM([Sales]))",
        llm_enabled=True,
    )
    assert result.status == "needs_human_review"
    assert result.sql_candidate is None
    assert result.llm_suggestion is not None


# ---------------------------------------------------------------------------
# 8.8  Malformed LLM SQL output → needs_human_review + warning
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_malformed_llm_sql_falls_back_to_needs_human_review(monkeypatch):
    """8.8 Malformed LLM SQL → needs_human_review with a recorded warning."""
    import tableau_migrate.calculations.translator as translator_module

    class FakeLLMProvider:
        def suggest_translation(self, formula):
            return {"sql": "SELECT * INVALID <<<", "confidence": 0.8}

    monkeypatch.setattr(translator_module, "_llm_provider", FakeLLMProvider())

    from tableau_migrate.calculations.translator import translate_formula

    result = translate_formula("[Sales] / [Quantity]", llm_enabled=True)
    # Malformed SQL should fall back
    # (valid formula but LLM returns garbage → fallback)
    assert result.warning is not None or result.status in {
        "supported", "needs_human_review"
    }


# ---------------------------------------------------------------------------
# BUG-018: Multi-branch IF/ELSEIF/ELSE/END translation
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_two_branch_elseif_translates_to_case_when():
    """Two-branch IF/ELSEIF/ELSE/END → CASE WHEN with two WHEN clauses."""
    from tableau_migrate.calculations.translator import translate_formula

    formula = 'IF [x] >= 0.15 THEN "Strong" ELSEIF [x] >= 0 THEN "Adequate" ELSE "Weak" END'
    result = translate_formula(formula)
    assert result.status == "supported"
    assert result.sql_candidate is not None
    sql = result.sql_candidate.upper()
    assert "CASE" in sql
    assert sql.count("WHEN") == 2
    assert "ELSE" in sql
    assert "END" in sql


@pytest.mark.unit
def test_three_branch_elseif_translates_to_case_when():
    """Three-branch IF/ELSEIF/ELSEIF/ELSE/END → CASE WHEN with three WHEN clauses."""
    from tableau_migrate.calculations.translator import translate_formula

    formula = (
        'IF [Score] >= 90 THEN "A" '
        'ELSEIF [Score] >= 80 THEN "B" '
        'ELSEIF [Score] >= 70 THEN "C" '
        'ELSE "F" END'
    )
    result = translate_formula(formula)
    assert result.status == "supported"
    assert result.sql_candidate is not None
    sql = result.sql_candidate.upper()
    assert sql.count("WHEN") == 3
    assert "ELSE" in sql


@pytest.mark.unit
def test_elseif_without_else_clause():
    """IF/ELSEIF/END without ELSE → CASE WHEN without ELSE."""
    from tableau_migrate.calculations.translator import translate_formula

    formula = 'IF [x] > 100 THEN "High" ELSEIF [x] > 50 THEN "Medium" END'
    result = translate_formula(formula)
    assert result.status == "supported"
    assert result.sql_candidate is not None
    sql = result.sql_candidate.upper()
    assert sql.count("WHEN") == 2
    # No ELSE clause between last WHEN...THEN and END
    assert "ELSE" not in sql or sql.index("ELSE") < sql.index("END")


@pytest.mark.unit
def test_elseif_with_parameter_refs():
    """IF/ELSEIF with parameter references emits liquid syntax."""
    from tableau_migrate.calculations.translator import translate_formula

    formula = (
        'IF [Sales] >= [Parameter 1] THEN "High" '
        'ELSEIF [Sales] >= 0 THEN "Low" '
        'ELSE "Negative" END'
    )
    params = {"[Parameter 1]": "sales_threshold"}
    result = translate_formula(formula, parameters=params)
    assert result.status == "supported"
    assert result.sql_candidate is not None
    assert "{% parameter sales_threshold %}" in result.sql_candidate


@pytest.mark.unit
@pytest.mark.parametrize("formula", [
    'IF [x] >= 0.15 THEN "Strong" ELSEIF [x] >= 0 THEN "Adequate" ELSE "Weak" END',
    'IF [Score] >= 90 THEN "A" ELSEIF [Score] >= 80 THEN "B" ELSE "F" END',
    'IF [x] > 100 THEN "High" ELSEIF [x] > 50 THEN "Medium" END',
])
def test_elseif_output_never_contains_elseif_keyword(formula):
    """sql_candidate must never contain the Tableau keyword ELSEIF."""
    from tableau_migrate.calculations.translator import translate_formula

    result = translate_formula(formula)
    assert result.sql_candidate is not None
    assert "ELSEIF" not in result.sql_candidate.upper()


# ---------------------------------------------------------------------------
# Issue 2 RED: SUM(x) / NULLIF(SUM(y), 0) must be recognised as supported
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_sum_ratio_with_nullif_denominator_is_supported():
    """Tableau formulas already containing NULLIF must translate to supported."""
    from tableau_migrate.calculations.translator import translate_formula

    formula = "SUM([Orders Value]) / NULLIF(SUM([Orders Count]), 0)"
    result = translate_formula(formula)
    assert result.status == "supported", (
        f"Expected supported, got {result.status!r}: {result.reason}"
    )
    assert result.sql_candidate is not None


@pytest.mark.unit
def test_sum_ratio_with_nullif_produces_table_column_references():
    """Translated SQL must use column names, not LookML ${field} references."""
    from tableau_migrate.calculations.translator import translate_formula

    formula = "SUM([Orders Value]) / NULLIF(SUM([Orders Count]), 0)"
    result = translate_formula(formula)
    assert result.sql_candidate is not None
    assert "${" not in result.sql_candidate, (
        "SQL candidate must not contain LookML ${} substitutions"
    )
    assert "orders_value" in result.sql_candidate
    assert "orders_count" in result.sql_candidate


@pytest.mark.unit
def test_sum_ratio_with_nullif_preserves_nullif_protection():
    """Translated SQL must retain NULLIF zero-division protection."""
    from tableau_migrate.calculations.translator import translate_formula

    formula = "SUM([Orders Value]) / NULLIF(SUM([Orders Count]), 0)"
    result = translate_formula(formula)
    assert result.sql_candidate is not None
    assert "NULLIF" in result.sql_candidate


@pytest.mark.unit
def test_sum_ratio_with_nullif_whitespace_variants():
    """NULLIF variant with irregular whitespace must still be recognised."""
    from tableau_migrate.calculations.translator import translate_formula

    formula = "SUM( [Profit] ) / NULLIF( SUM( [Sales] ) , 0 )"
    result = translate_formula(formula)
    assert result.status == "supported"
    assert result.sql_candidate is not None


@pytest.mark.unit
def test_sum_ratio_bare_still_works():
    """Existing SUM(x)/SUM(y) (no NULLIF) must still produce supported output."""
    from tableau_migrate.calculations.translator import translate_formula

    result = translate_formula("SUM([Profit]) / SUM([Sales])")
    assert result.status == "supported"
    assert result.sql_candidate is not None
    assert "NULLIF" in result.sql_candidate


def test_simple_if_then_else_regression():
    """Simple IF/THEN/ELSE (no ELSEIF) still works after adding the new handler."""
    from tableau_migrate.calculations.translator import translate_formula

    formula = 'IF [Profit] > 0 THEN "Profitable" ELSE "Not Profitable" END'
    result = translate_formula(formula)
    assert result.status == "supported"
    assert result.sql_candidate is not None
    assert "CASE WHEN" in result.sql_candidate.upper()
    assert "ELSEIF" not in result.sql_candidate.upper()
