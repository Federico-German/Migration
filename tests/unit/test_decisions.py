"""RED tests for migration decisions: auto + assisted (tasks 9.1-9.8)."""

import pytest


def _make_decision_item(
    object_id="field_abc",
    object_name="Sales",
    object_type="field",
    category="measure",
    confidence=0.95,
    reason="Numeric measure field.",
    is_unsupported=False,
):
    from tableau_migrate.decisions.engine import DecisionItem
    return DecisionItem(
        object_id=object_id,
        object_name=object_name,
        object_type=object_type,
        category=category,
        confidence=confidence,
        reason=reason,
        is_unsupported=is_unsupported,
    )


# ---------------------------------------------------------------------------
# 9.1  High-confidence auto decision produces log entry with required fields
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_high_confidence_auto_decision_produces_log_entry():
    """9.1 High-confidence auto decision proceeds and logs all required fields."""
    from tableau_migrate.decisions.engine import DecisionEngine

    engine = DecisionEngine(mode="auto", confidence_threshold=0.8)
    item = _make_decision_item(confidence=0.95)
    result = engine.process(item)

    assert result.decision_log_entry is not None
    log = result.decision_log_entry
    assert log.object_id == item.object_id
    assert log.confidence == item.confidence
    assert log.reason
    assert log.source == "auto"
    assert log.decision is not None


# ---------------------------------------------------------------------------
# 9.2  Low-confidence auto decision records a warning
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_low_confidence_auto_decision_records_warning():
    """9.2 Low-confidence auto decision applies default behavior and warns."""
    from tableau_migrate.decisions.engine import DecisionEngine

    engine = DecisionEngine(mode="auto", confidence_threshold=0.8)
    item = _make_decision_item(confidence=0.3, category="needs_human_review")
    result = engine.process(item)

    assert result.decision_log_entry is not None
    assert result.warning is not None


# ---------------------------------------------------------------------------
# 9.3  Auto-mode workflow never enters paused state
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_auto_mode_never_pauses():
    """9.3 Auto-mode never enters a paused-for-decision state."""
    from tableau_migrate.decisions.engine import DecisionEngine

    engine = DecisionEngine(mode="auto", confidence_threshold=0.8)
    items = [
        _make_decision_item(confidence=0.9),
        _make_decision_item(
            object_id="field_low",
            confidence=0.2,
            category="needs_human_review",
        ),
    ]
    for item in items:
        result = engine.process(item)
        assert not result.paused, f"Auto mode should never pause; got paused for {item.object_id}"


# ---------------------------------------------------------------------------
# 9.4  Assisted mode emits a DecisionRequest with required fields
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_assisted_mode_emits_decision_request():
    """9.4 Assisted mode emits a DecisionRequest with all required fields."""
    from tableau_migrate.decisions.engine import DecisionEngine

    engine = DecisionEngine(mode="assisted", confidence_threshold=0.8)
    item = _make_decision_item(confidence=0.3, category="needs_human_review")
    result = engine.process(item)

    assert result.paused is True
    req = result.decision_request
    assert req is not None
    assert req.decision_id
    assert req.object_id == item.object_id
    assert req.object_name == item.object_name
    assert req.reason
    assert req.confidence == item.confidence
    assert len(req.options) >= 1
    assert any(opt.recommended for opt in req.options)


# ---------------------------------------------------------------------------
# 9.5  DecisionResponse is applied, recorded with source: human
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_decision_response_applied_and_recorded_as_human():
    """9.5 A DecisionResponse is applied and recorded with source='human'."""
    from tableau_migrate.decisions.engine import DecisionEngine, DecisionResponse

    engine = DecisionEngine(mode="assisted", confidence_threshold=0.8)
    item = _make_decision_item(confidence=0.3, category="needs_human_review")
    result = engine.process(item)

    req = result.decision_request
    response = DecisionResponse(
        decision_id=req.decision_id,
        chosen_option_id=req.options[0].id,
    )
    resumed = engine.apply_response(response)

    assert resumed.decision_log_entry is not None
    assert resumed.decision_log_entry.source == "human"
    assert resumed.decision_log_entry.decision == req.options[0].id


# ---------------------------------------------------------------------------
# 9.6  Final decision log contains both auto and human entries
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_decision_log_contains_auto_and_human_entries():
    """9.6 Mixed-mode run produces log entries with source='auto' and 'human'."""
    from tableau_migrate.decisions.engine import DecisionEngine, DecisionResponse

    engine = DecisionEngine(mode="assisted", confidence_threshold=0.8)

    # High-confidence item: auto decision
    auto_item = _make_decision_item(
        object_id="field_high", confidence=0.95
    )
    auto_result = engine.process(auto_item)
    assert auto_result.decision_log_entry.source == "auto"

    # Low-confidence item: pause → human response
    human_item = _make_decision_item(
        object_id="field_low", confidence=0.2, category="needs_human_review"
    )
    paused = engine.process(human_item)
    req = paused.decision_request
    response = DecisionResponse(
        decision_id=req.decision_id,
        chosen_option_id=req.options[0].id,
    )
    engine.apply_response(response)

    logs = engine.get_decision_log()
    sources = {entry.source for entry in logs}
    assert "auto" in sources
    assert "human" in sources


# ---------------------------------------------------------------------------
# 9.7  LLM-assisted entries carry provider/model; deterministic ones don't
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_llm_assisted_log_entry_has_provider_and_model():
    """9.7 LLM-assisted log entries carry provider/model; deterministic ones don't."""
    from tableau_migrate.decisions.engine import MigrationDecisionLogEntry

    llm_entry = MigrationDecisionLogEntry(
        object_id="field_abc",
        object_type="field",
        original_name="Sales",
        decision="calculated_measure",
        confidence=0.75,
        reason="LLM suggested.",
        source="auto",
        provider="openai",
        model="gpt-4",
        input_summary="classify field",
        output_summary="calculated_measure",
    )
    assert llm_entry.provider == "openai"
    assert llm_entry.model == "gpt-4"
    assert llm_entry.input_summary
    assert llm_entry.output_summary

    det_entry = MigrationDecisionLogEntry(
        object_id="field_xyz",
        object_type="field",
        original_name="Category",
        decision="dimension",
        confidence=1.0,
        reason="Deterministic rule.",
        source="auto",
    )
    assert det_entry.provider is None
    assert det_entry.model is None


# ---------------------------------------------------------------------------
# 9.8  Unsupported feature creates an entry with required fields
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_unsupported_feature_creates_report_entry():
    """9.8 Unsupported feature produces an entry with all required fields."""
    from tableau_migrate.decisions.engine import DecisionEngine

    engine = DecisionEngine(mode="auto", confidence_threshold=0.8)
    item = _make_decision_item(
        object_id="field_lod",
        object_name="Sales per Customer",
        object_type="field",
        category="unsupported",
        confidence=1.0,
        reason="LOD expression detected.",
        is_unsupported=True,
    )
    result = engine.process(item)

    assert result.unsupported_feature_entry is not None
    entry = result.unsupported_feature_entry
    assert entry.feature_type
    assert entry.source_object_id == "field_lod"
    assert entry.reason
    assert entry.recommended_next_action
