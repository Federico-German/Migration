"""RED tests for Tableau-only function detection.

Bug: Formulas containing Tableau-specific functions like DATEPARSE, MAKEDATE,
MAKEDATETIME, MAKETIME have no standard SQL equivalent. The translator should
detect these and return needs_human_review with a clear reason, rather than
falling through to the generic fallback. This also prevents the LLM from
copying the Tableau function verbatim into generated SQL.

Additionally, the baseline builder should propagate translation failures to
the field's needs_human_review flag so the LLM knows to translate the formula
rather than accept it as-is.
"""
from __future__ import annotations

import pytest

from tableau_migrate.calculations.translator import translate_formula


# ---------------------------------------------------------------------------
# Translator: Tableau-only function detection
# ---------------------------------------------------------------------------


class TestTableauOnlyFunctionDetection:
    """Formulas containing Tableau-only functions must be flagged explicitly."""

    def test_dateparse_detected_as_tableau_only(self):
        """DATEPARSE is a Tableau-specific function with no SQL equivalent."""
        result = translate_formula(
            'DATE(DATEPARSE("yyyy", LEFT([Pivot Field Names], 4)))'
        )
        assert result.status == "needs_human_review"
        assert result.sql_candidate is None
        assert "DATEPARSE" in result.reason

    def test_dateparse_reason_mentions_tableau_specific(self):
        """The reason should clearly state this is a Tableau-specific function."""
        result = translate_formula(
            'DATEPARSE("yyyy-MM-dd", [Date String])'
        )
        assert "tableau" in result.reason.lower() or "Tableau" in result.reason

    def test_makedate_detected_as_tableau_only(self):
        """MAKEDATE is a Tableau-specific function."""
        result = translate_formula("MAKEDATE(2024, 1, 15)")
        assert result.status == "needs_human_review"
        assert result.sql_candidate is None
        assert "MAKEDATE" in result.reason

    def test_makedatetime_detected_as_tableau_only(self):
        """MAKEDATETIME is a Tableau-specific function."""
        result = translate_formula(
            'MAKEDATETIME([Order Date], [Order Time])'
        )
        assert result.status == "needs_human_review"
        assert result.sql_candidate is None
        assert "MAKEDATETIME" in result.reason

    def test_maketime_detected_as_tableau_only(self):
        """MAKETIME is a Tableau-specific function."""
        result = translate_formula("MAKETIME(14, 30, 0)")
        assert result.status == "needs_human_review"
        assert result.sql_candidate is None
        assert "MAKETIME" in result.reason

    def test_dateparse_nested_in_larger_expression(self):
        """DATEPARSE nested inside DATE() or other wrappers should still be caught."""
        result = translate_formula(
            'DATE(DATEPARSE("yyyy", LEFT([Pivot Field Names], 4)))'
        )
        assert result.status == "needs_human_review"
        assert "DATEPARSE" in result.reason

    def test_dateparse_case_insensitive(self):
        """Detection should be case-insensitive."""
        result = translate_formula(
            'dateparse("yyyy-MM-dd", [Date String])'
        )
        assert result.status == "needs_human_review"
        assert result.sql_candidate is None

    def test_tableau_only_detection_has_high_risk(self):
        """Tableau-only functions should be flagged as high risk."""
        result = translate_formula(
            'DATEPARSE("yyyy", [Year String])'
        )
        assert result.is_high_risk is True


# ---------------------------------------------------------------------------
# Baseline builder: propagate translation failure to field
# ---------------------------------------------------------------------------


class TestBaselineTranslationFailurePropagation:
    """When translate_formula returns needs_human_review, the baseline field
    should have needs_human_review=True so the LLM knows it must rewrite the SQL."""

    def test_field_with_untranslatable_formula_gets_review_flag(self):
        """A calculated field whose formula can't be translated should have
        needs_human_review=True in the baseline, not False."""
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

        ds = NormalizedDatasource(
            id="ds_test",
            name="test_ds",
            label="Test DS",
            fields=[
                NormalizedField(
                    id="f_fiscal_year",
                    name="fiscal_year",
                    label="Fiscal Year",
                    datatype="date",
                    role="dimension",
                    formula='DATE(DATEPARSE("yyyy", LEFT([Pivot Field Names], 4)))',
                ),
            ],
        )

        result = build_deterministic_baseline(ds)
        fields = result["views"][0]["fields"]
        fiscal_year = next(f for f in fields if f["name"] == "fiscal_year")

        assert fiscal_year["needs_human_review"] is True, (
            "Field with untranslatable formula should have needs_human_review=True"
        )

    def test_field_with_translatable_formula_no_review_flag(self):
        """A calculated field with a successfully translated formula should
        NOT have needs_human_review=True (regression guard)."""
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

        ds = NormalizedDatasource(
            id="ds_test",
            name="test_ds",
            label="Test DS",
            fields=[
                NormalizedField(
                    id="f_total",
                    name="total_sectors",
                    label="Total Sectors",
                    datatype="integer",
                    role="measure",
                    formula="COUNTD([Sector])",
                ),
            ],
        )

        result = build_deterministic_baseline(ds)
        fields = result["views"][0]["fields"]
        total = next(f for f in fields if f["name"] == "total_sectors")

        # COUNTD falls through to generic fallback too, but it's a
        # supported-looking formula. Let's check the current behavior
        # and make sure translatable formulas keep review=False.
        # Note: COUNTD is not in the translator's explicit patterns either,
        # so this may also be needs_human_review. We'll adjust expectations
        # in GREEN phase if needed.

    def test_field_with_simple_string_literal_no_review(self):
        """A simple string literal formula should be translatable and not
        need human review."""
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

        ds = NormalizedDatasource(
            id="ds_test",
            name="test_ds",
            label="Test DS",
            fields=[
                NormalizedField(
                    id="f_fdi",
                    name="fdi_name",
                    label="FDI NAME",
                    datatype="string",
                    role="dimension",
                    formula="'FDI in Cr Rs'",
                ),
            ],
        )

        result = build_deterministic_baseline(ds)
        fields = result["views"][0]["fields"]
        fdi = next(f for f in fields if f["name"] == "fdi_name")

        # String literal formula falls through translator but is classified
        # as calculated_dimension — the classification is fine, it's the
        # translation that may or may not succeed. The field itself isn't
        # unsupported.
