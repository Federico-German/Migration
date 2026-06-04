"""RED tests for field classification (tasks 7.1-7.6)."""

import pytest


def _make_field(
    name="field",
    datatype="real",
    role="measure",
    formula=None,
    is_parameter=False,
):
    from tableau_migrate.semantic.models import NormalizedField
    return NormalizedField(
        id=f"field_{name}",
        name=name,
        label=name.replace("_", " ").title(),
        datatype=datatype,
        role=role,
        formula=formula,
    )


# ---------------------------------------------------------------------------
# 7.1  Core type mapping: measure / dimension / date_dimension_group / parameter
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_numeric_measure_classified_as_measure():
    """7.1a Numeric field with measure role → 'measure'."""
    from tableau_migrate.classification.rules import classify_field

    field = _make_field(name="sales", datatype="real", role="measure")
    result = classify_field(field)
    assert result.category == "measure"


@pytest.mark.unit
def test_string_dimension_classified_as_dimension():
    """7.1b Non-aggregated string field → 'dimension'."""
    from tableau_migrate.classification.rules import classify_field

    field = _make_field(name="category", datatype="string", role="dimension")
    result = classify_field(field)
    assert result.category == "dimension"


@pytest.mark.unit
def test_date_dimension_classified_as_date_dimension_group():
    """7.1c Non-aggregated date field → 'date_dimension_group'."""
    from tableau_migrate.classification.rules import classify_field

    field = _make_field(name="order_date", datatype="date", role="dimension")
    result = classify_field(field)
    assert result.category == "date_dimension_group"


@pytest.mark.unit
def test_integer_measure_classified_as_measure():
    """7.1d Integer field with measure role → 'measure'."""
    from tableau_migrate.classification.rules import classify_field

    field = _make_field(name="quantity", datatype="integer", role="measure")
    result = classify_field(field)
    assert result.category == "measure"


# ---------------------------------------------------------------------------
# 7.2  Unsupported/ambiguous calculations map to unsupported or needs_human_review
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_table_calculation_classified_as_unsupported():
    """7.2a Field with a table calculation formula → 'unsupported'."""
    from tableau_migrate.classification.rules import classify_field

    field = _make_field(
        name="running_total",
        datatype="real",
        role="measure",
        formula="RUNNING_TOTAL(SUM([Sales]))",
    )
    result = classify_field(field)
    assert result.category in {"unsupported", "needs_human_review"}


@pytest.mark.unit
def test_lod_expression_classified_as_unsupported():
    """7.2b Field with a LOD expression formula → 'unsupported' or 'needs_human_review'."""
    from tableau_migrate.classification.rules import classify_field

    field = _make_field(
        name="sales_per_customer",
        datatype="real",
        role="measure",
        formula="{FIXED [Customer Name] : SUM([Sales])}",
    )
    result = classify_field(field)
    assert result.category in {"unsupported", "needs_human_review"}


# ---------------------------------------------------------------------------
# 7.3  Every classification result carries confidence in [0.0, 1.0] and reason
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_classification_has_confidence_and_reason():
    """7.3 Every classification carries confidence in [0,1] and a non-empty reason."""
    from tableau_migrate.classification.rules import classify_field

    fields = [
        _make_field(name="sales", datatype="real", role="measure"),
        _make_field(name="category", datatype="string", role="dimension"),
        _make_field(name="order_date", datatype="date", role="dimension"),
        _make_field(
            name="running_total",
            datatype="real",
            role="measure",
            formula="RUNNING_TOTAL(SUM([Sales]))",
        ),
    ]
    for field in fields:
        result = classify_field(field)
        assert 0.0 <= result.confidence <= 1.0, (
            f"confidence out of range for {field.name}: {result.confidence}"
        )
        assert result.reason, f"empty reason for {field.name}"


# ---------------------------------------------------------------------------
# 7.4  Deterministic classifications never invoke the OpenAI mock
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_deterministic_classification_never_calls_openai(openai_mock_that_fails, monkeypatch):
    """7.4 Deterministic rule-based classifications do not call OpenAI."""
    import tableau_migrate.classification.rules as rules_module
    monkeypatch.setattr(
        rules_module, "_llm_provider", openai_mock_that_fails, raising=False
    )

    from tableau_migrate.classification.rules import classify_field

    field = _make_field(name="sales", datatype="real", role="measure")
    result = classify_field(field)
    assert result.category == "measure"


# ---------------------------------------------------------------------------
# 7.5  Ambiguous fields with LLM disabled → needs_human_review, no OpenAI call
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_ambiguous_field_without_llm_falls_back_to_needs_human_review(
    openai_mock_that_fails, monkeypatch
):
    """7.5 Ambiguous field with LLM disabled → needs_human_review, no API call."""
    import tableau_migrate.classification.rules as rules_module
    monkeypatch.setattr(
        rules_module, "_llm_provider", openai_mock_that_fails, raising=False
    )

    from tableau_migrate.classification.rules import classify_field

    # A field with an unknown/ambiguous datatype and a formula that isn't
    # obviously supported or unsupported
    field = _make_field(
        name="custom_calc",
        datatype="real",
        role="measure",
        formula="ATTR([Category])",  # uncommon function, ambiguous
    )
    result = classify_field(field, llm_enabled=False)
    assert result.category == "needs_human_review"


# ---------------------------------------------------------------------------
# 7.6  Ambiguous fields with LLM enabled invoke OpenAI through the abstraction
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_ambiguous_field_with_llm_enabled_invokes_provider(monkeypatch):
    """7.6 Ambiguous field with LLM enabled calls provider and records metadata."""
    from tableau_migrate.classification.rules import classify_field

    call_log = []

    class FakeProvider:
        model = "gpt-4"

        def classify_field(self, field_info):
            call_log.append(field_info)
            return {
                "category": "calculated_measure",
                "confidence": 0.75,
                "reason": "LLM suggested calculated_measure",
            }

    import tableau_migrate.classification.rules as rules_module
    monkeypatch.setattr(rules_module, "_llm_provider", FakeProvider())

    field = _make_field(
        name="custom_calc",
        datatype="real",
        role="measure",
        formula="ATTR([Category])",
    )
    result = classify_field(field, llm_enabled=True)

    assert len(call_log) == 1
    assert result.category == "calculated_measure"
    assert result.provider == "openai" or result.provider is not None
    assert result.model is not None
    assert 0.0 <= result.confidence <= 1.0
