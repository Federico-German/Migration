"""Tests for translate_formula() with parameters dict (task 5.1)."""
from tableau_migrate.calculations.translator import translate_formula

PARAMS = {
    "[Parameter 1]": "sales_threshold",
    "[Parameter 2]": "select_region",
}


class TestTranslateFormulaWithParameters:
    def test_if_formula_with_parameter_ref_emits_liquid(self):
        formula = (
            'IF [Sales] >= [Parameter 1] THEN "Above" ELSE "Below" END'
        )
        result = translate_formula(formula, parameters=PARAMS)
        assert result.status == "supported"
        assert "{% parameter sales_threshold %}" in result.sql_candidate

    def test_if_formula_regular_field_unchanged(self):
        formula = 'IF [Sales] >= [Parameter 1] THEN "Above" ELSE "Below" END'
        result = translate_formula(formula, parameters=PARAMS)
        assert "sales" in result.sql_candidate

    def test_arithmetic_with_parameter_ref_emits_liquid(self):
        formula = "[Sales] + [Parameter 1]"
        result = translate_formula(formula, parameters=PARAMS)
        assert result.status == "supported"
        assert "{% parameter sales_threshold %}" in result.sql_candidate

    def test_iif_with_parameter_ref_emits_liquid(self):
        formula = 'IIF([Sales] > [Parameter 1], "High", "Low")'
        result = translate_formula(formula, parameters=PARAMS)
        assert result.status == "supported"
        assert "{% parameter sales_threshold %}" in result.sql_candidate

    def test_formula_with_no_parameters_unchanged(self):
        formula = 'IF [Sales] > 100 THEN "High" ELSE "Low" END'
        result_with = translate_formula(formula, parameters=PARAMS)
        result_without = translate_formula(formula, parameters={})
        assert result_with.sql_candidate == result_without.sql_candidate

    def test_empty_parameters_dict_is_backward_compatible(self):
        formula = 'IF [Sales] > 100 THEN "High" ELSE "Low" END'
        result = translate_formula(formula, parameters={})
        assert result.status == "supported"

    def test_no_parameters_arg_is_backward_compatible(self):
        formula = 'IF [Sales] > 100 THEN "High" ELSE "Low" END'
        result = translate_formula(formula)
        assert result.status == "supported"

    def test_case_when_with_parameter_ref(self):
        formula = (
            "CASE [Select Region] WHEN [Parameter 2] THEN 1 ELSE 0 END"
        )
        result = translate_formula(
            formula, parameters={"[Parameter 2]": "select_region"}
        )
        assert result.status == "supported"
        assert "{% parameter select_region %}" in result.sql_candidate
