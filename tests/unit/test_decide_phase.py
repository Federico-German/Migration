"""Tests for run_decide_phase (Section 3 RED + Section 4 GREEN)."""


def _make_state(views=None, mode="auto", confidence_threshold=None):
    state = {
        "mode": mode,
        "config": {},
        "semantic_model": {"views": views or []},
    }
    if confidence_threshold is not None:
        state["config"]["confidence_threshold"] = confidence_threshold
    return state


def _make_view(name, fields):
    return {"name": name, "fields": fields}


def _make_field(name, original_name=None, lookml_type="dimension",
                confidence=0.95, formula=None):
    return {
        "name": name,
        "original_name": original_name or f"[{name}]",
        "lookml_type": lookml_type,
        "confidence": confidence,
        "formula": formula,
    }


class TestDecidePhaseBasic:
    """3.1 — one decision log entry per field."""

    def test_one_log_entry_per_field(self):
        from tableau_migrate.agent.phases import run_decide_phase

        fields = [
            _make_field("order_id"),
            _make_field("sales"),
        ]
        state = _make_state(views=[_make_view("orders", fields)])
        result = run_decide_phase(state)

        assert "decision_log" in result
        assert len(result["decision_log"]) == 2

    def test_log_entry_has_required_keys(self):
        from tableau_migrate.agent.phases import run_decide_phase

        fields = [_make_field("order_id")]
        state = _make_state(views=[_make_view("orders", fields)])
        result = run_decide_phase(state)

        entry = result["decision_log"][0]
        assert "object_id" in entry
        assert "object_type" in entry
        assert "original_name" in entry
        assert "decision" in entry
        assert "confidence" in entry

    def test_log_entry_object_type_is_field(self):
        from tableau_migrate.agent.phases import run_decide_phase

        fields = [_make_field("order_id")]
        state = _make_state(views=[_make_view("orders", fields)])
        result = run_decide_phase(state)

        assert result["decision_log"][0]["object_type"] == "field"


class TestDecidePhaseUnsupported:
    """3.2 — unsupported fields produce UnsupportedFeatureEntry dicts."""

    def test_unsupported_field_produces_entry(self):
        from tableau_migrate.agent.phases import run_decide_phase

        fields = [_make_field("bad_calc", lookml_type="unsupported")]
        state = _make_state(views=[_make_view("orders", fields)])
        result = run_decide_phase(state)

        assert "unsupported_features" in result
        assert len(result["unsupported_features"]) == 1

    def test_unsupported_entry_has_required_keys(self):
        from tableau_migrate.agent.phases import run_decide_phase

        fields = [_make_field("bad_calc", lookml_type="unsupported")]
        state = _make_state(views=[_make_view("orders", fields)])
        result = run_decide_phase(state)

        entry = result["unsupported_features"][0]
        assert "feature_type" in entry
        assert "source_object_id" in entry
        assert "reason" in entry
        assert "recommended_next_action" in entry

    def test_supported_field_produces_no_unsupported_entry(self):
        from tableau_migrate.agent.phases import run_decide_phase

        fields = [_make_field("order_id", lookml_type="dimension")]
        state = _make_state(views=[_make_view("orders", fields)])
        result = run_decide_phase(state)

        assert result.get("unsupported_features", []) == []


class TestDecidePhaseWarnings:
    """3.3 — low-confidence fields get human_review_recommended=True."""

    def test_low_confidence_field_gets_human_review_flag(self):
        from tableau_migrate.agent.phases import run_decide_phase

        fields = [_make_field("risky_calc", confidence=0.5)]
        state = _make_state(views=[_make_view("orders", fields)])
        result = run_decide_phase(state)

        entry = result["decision_log"][0]
        assert entry.get("human_review_recommended") is True

    def test_high_confidence_field_does_not_get_human_review_flag(self):
        from tableau_migrate.agent.phases import run_decide_phase

        fields = [_make_field("order_id", confidence=0.95)]
        state = _make_state(views=[_make_view("orders", fields)])
        result = run_decide_phase(state)

        entry = result["decision_log"][0]
        assert entry.get("human_review_recommended") is False

    def test_low_confidence_produces_warning(self):
        from tableau_migrate.agent.phases import run_decide_phase

        fields = [_make_field("risky_calc", confidence=0.5)]
        state = _make_state(views=[_make_view("orders", fields)])
        result = run_decide_phase(state)

        warnings = result.get("warnings", {})
        decide_warnings = warnings.get("decide", [])
        assert len(decide_warnings) > 0


class TestDecidePhaseViewQualifiedId:
    """3.4 — fields from different views get view-qualified object_id."""

    def test_object_id_is_view_qualified(self):
        from tableau_migrate.agent.phases import run_decide_phase

        views = [
            _make_view("orders", [_make_field("id")]),
            _make_view("customers", [_make_field("id")]),
        ]
        state = _make_state(views=views)
        result = run_decide_phase(state)

        object_ids = [e["object_id"] for e in result["decision_log"]]
        assert "orders.id" in object_ids
        assert "customers.id" in object_ids

    def test_object_id_format_is_view_dot_field(self):
        from tableau_migrate.agent.phases import run_decide_phase

        views = [_make_view("sales_ds", [_make_field("revenue")])]
        state = _make_state(views=views)
        result = run_decide_phase(state)

        assert result["decision_log"][0]["object_id"] == "sales_ds.revenue"


class TestBuildDecideReason:
    """_build_decide_reason produces audit-trail strings."""

    def test_uses_llm_reasoning_when_present(self):
        from tableau_migrate.agent.phases import _build_decide_reason
        field = {"reasoning": "Tableau role=measure from source", "formula": None}
        assert _build_decide_reason(
            field) == "Tableau role=measure from source"

    def test_falls_back_when_reasoning_is_classified(self):
        from tableau_migrate.agent.phases import _build_decide_reason
        field = {"reasoning": "classified", "formula": None,
                 "lookml_type": "dimension", "datatype": "string"}
        reason = _build_decide_reason(field)
        assert "source metadata" in reason

    def test_raw_field_includes_role_and_datatype(self):
        from tableau_migrate.agent.phases import _build_decide_reason
        field = {"reasoning": None, "formula": None,
                 "lookml_type": "measure", "datatype": "real"}
        reason = _build_decide_reason(field)
        assert "datatype=real" in reason
        assert "source metadata" in reason

    def test_raw_boolean_field_mentions_yesno(self):
        from tableau_migrate.agent.phases import _build_decide_reason
        field = {"reasoning": "", "formula": None,
                 "lookml_type": "dimension", "datatype": "boolean"}
        reason = _build_decide_reason(field)
        assert "yesno" in reason

    def test_date_field_mentions_dimension_group(self):
        from tableau_migrate.agent.phases import _build_decide_reason
        field = {"reasoning": "", "formula": None,
                 "lookml_type": "dimension_group", "datatype": "date"}
        reason = _build_decide_reason(field)
        assert "dimension_group" in reason or "timeframes" in reason

    def test_calculated_measure_includes_formula(self):
        from tableau_migrate.agent.phases import _build_decide_reason
        field = {"reasoning": None, "formula": "[Profit]/[Sales]",
                 "lookml_type": "measure", "datatype": "real"}
        reason = _build_decide_reason(field)
        assert "[Profit]/[Sales]" in reason
        assert "measure" in reason

    def test_unsupported_formula_explains_lod(self):
        from tableau_migrate.agent.phases import _build_decide_reason
        field = {"reasoning": None,
                 "formula": "{ FIXED [Category] : SUM([Sales]) }",
                 "lookml_type": "unsupported", "datatype": "real"}
        reason = _build_decide_reason(field)
        assert "unsupported" in reason.lower()
        assert "{ FIXED [Category] : SUM([Sales]) }" in reason


class TestBuildDecideAssumptions:
    """_build_decide_assumptions logs implicit choices."""

    def test_division_formula_warns_zero(self):
        from tableau_migrate.agent.phases import _build_decide_assumptions
        field = {"formula": "[Profit]/[Sales]", "lookml_type": "measure",
                 "datatype": "real", "primary_key": False}
        assumptions = _build_decide_assumptions(field)
        assert "Division-by-zero" in assumptions or "NULLIF" in assumptions

    def test_datediff_notes_null_behavior(self):
        from tableau_migrate.agent.phases import _build_decide_assumptions
        field = {"formula": "DATEDIFF('day',[Order Date],[Ship Date])",
                 "lookml_type": "measure", "datatype": "integer",
                 "primary_key": False}
        assumptions = _build_decide_assumptions(field)
        assert "NULL" in assumptions

    def test_primary_key_noted_in_assumptions(self):
        from tableau_migrate.agent.phases import _build_decide_assumptions
        field = {"formula": None, "lookml_type": "dimension",
                 "datatype": "string", "primary_key": True}
        assumptions = _build_decide_assumptions(field)
        assert "primary key" in assumptions.lower()

    def test_boolean_field_notes_yesno_coercion(self):
        from tableau_migrate.agent.phases import _build_decide_assumptions
        field = {"formula": None, "lookml_type": "dimension",
                 "datatype": "boolean", "primary_key": False}
        assumptions = _build_decide_assumptions(field)
        assert "yesno" in assumptions.lower() or "boolean" in assumptions.lower()

    def test_plain_dimension_has_no_assumptions(self):
        from tableau_migrate.agent.phases import _build_decide_assumptions
        field = {"formula": None, "lookml_type": "dimension",
                 "datatype": "string", "primary_key": False}
        assert _build_decide_assumptions(field) == ""

    def test_date_field_notes_timeframes(self):
        from tableau_migrate.agent.phases import _build_decide_assumptions
        field = {"formula": None, "lookml_type": "dimension_group",
                 "datatype": "date", "primary_key": False}
        assumptions = _build_decide_assumptions(field)
        assert "timeframes" in assumptions.lower() or "Timeframes" in assumptions


class TestDecidePhaseEmptyModel:
    """3.5 — empty semantic model produces empty decision log."""

    def test_empty_views_produces_empty_decision_log(self):
        from tableau_migrate.agent.phases import run_decide_phase

        state = _make_state(views=[])
        result = run_decide_phase(state)

        assert result["decision_log"] == []
        assert result.get("unsupported_features", []) == []

    def test_view_with_no_fields_produces_empty_decision_log(self):
        from tableau_migrate.agent.phases import run_decide_phase

        state = _make_state(views=[_make_view("empty_view", [])])
        result = run_decide_phase(state)

        assert result["decision_log"] == []
