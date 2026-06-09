"""Tests for deterministic baseline changes (tasks 2.1, 4.5, 5.7).

RED phase: tests must fail before implementation.
"""
from __future__ import annotations

from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField


def _make_param_field(name: str = "age_bin_parameter") -> NormalizedField:
    return NormalizedField(
        id="field_param",
        name=name,
        label="Age (bin) Parameter",
        datatype="integer",
        is_parameter=True,
        param_domain_type="range",
        param_default_value="10",
    )


def _make_ds(fields):
    return NormalizedDatasource(
        id="ds_abc",
        name="parameters",
        label="Parameters",
        fields=fields,
    )


# ---------------------------------------------------------------------------
# 2.1 RED: _build_parameter_field_dict returns lookml_type="parameter"
# ---------------------------------------------------------------------------

class TestParameterLookmlType:
    def test_build_parameter_field_dict_returns_parameter_lookml_type(self):
        """_build_parameter_field_dict must return lookml_type='parameter'."""
        from tableau_migrate.agent.baseline import _build_parameter_field_dict

        nf = _make_param_field()
        result = _build_parameter_field_dict(nf)
        assert result["lookml_type"] == "parameter", (
            f"Expected 'parameter', got {result['lookml_type']!r}"
        )

    def test_baseline_parameter_field_has_parameter_lookml_type(self):
        """build_deterministic_baseline for param-only DS must emit lookml_type='parameter'."""
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = _make_ds([_make_param_field()])
        result = build_deterministic_baseline(ds)
        fields = result["views"][0]["fields"]
        assert fields[0]["lookml_type"] == "parameter"


# ---------------------------------------------------------------------------
# 4.5 RED: build_deterministic_baseline handles bin fields
# ---------------------------------------------------------------------------

class TestBaselineBinFields:
    def _make_static_bin_field(self) -> NormalizedField:
        return NormalizedField(
            id="field_bin",
            name="monthly_income_bin",
            label="Monthly Income (bin)",
            datatype="integer",
            role="dimension",
            formula="[MonthlyIncome]",
            calculation_class="bin",
            bin_size=5297.0,
            bin_peg=0.0,
        )

    def _make_dynamic_bin_field(self) -> NormalizedField:
        return NormalizedField(
            id="field_bin2",
            name="age_bin",
            label="Age (bin)",
            datatype="integer",
            role="dimension",
            formula="[Age]",
            calculation_class="bin",
            bin_size_parameter="age_bin_parameter",
        )

    def _make_ds_with_bin(self, field: NormalizedField) -> NormalizedDatasource:
        return NormalizedDatasource(
            id="ds_hr",
            name="hr_data",
            label="HR Data",
            fields=[field],
        )

    def test_static_bin_baseline_emits_bin_metadata(self):
        """Static bin field must produce FieldSchema with bin metadata."""
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = self._make_ds_with_bin(self._make_static_bin_field())
        result = build_deterministic_baseline(ds)
        field = result["views"][0]["fields"][0]

        assert field["lookml_type"] == "dimension"
        assert field["calculation_class"] == "bin"
        assert field["bin_size"] == 5297.0
        assert field["bin_peg"] == 0.0

    def test_dynamic_bin_baseline_emits_liquid_sql(self):
        """Dynamic bin field must produce sql with FLOOR/parameter liquid syntax."""
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = self._make_ds_with_bin(self._make_dynamic_bin_field())
        result = build_deterministic_baseline(ds)
        field = result["views"][0]["fields"][0]

        assert field["lookml_type"] == "dimension"
        assert field["calculation_class"] == "bin"
        sql = field.get("sql") or ""
        assert "FLOOR" in sql
        assert "{% parameter" in sql


# ---------------------------------------------------------------------------
# 5.7 RED: _infer_measure_type with derivation-based aggregation (Avg → average)
# ---------------------------------------------------------------------------

class TestInferMeasureTypeDerivation:
    def test_avg_derivation_gives_average(self):
        """aggregation='Avg' (from worksheet derivation) must map to 'average'."""
        from tableau_migrate.agent.baseline import _infer_measure_type

        result = _infer_measure_type("real", aggregation="Avg")
        assert result == "average", f"Expected 'average', got {result!r}"

    def test_sum_derivation_maps_to_sum(self):
        from tableau_migrate.agent.baseline import _infer_measure_type

        result = _infer_measure_type("real", aggregation="Sum")
        assert result == "sum"

    def test_count_derivation_maps_to_count(self):
        from tableau_migrate.agent.baseline import _infer_measure_type

        result = _infer_measure_type("integer", aggregation="Count")
        assert result == "count"

    def test_min_derivation_maps_to_min(self):
        from tableau_migrate.agent.baseline import _infer_measure_type

        result = _infer_measure_type("real", aggregation="Min")
        assert result == "min"

    def test_max_derivation_maps_to_max(self):
        from tableau_migrate.agent.baseline import _infer_measure_type

        result = _infer_measure_type("real", aggregation="Max")
        assert result == "max"

    def test_aggregation_tier1_beats_derivation(self):
        """Tier-1 lowercase 'sum' must still win over any derivation value."""
        from tableau_migrate.agent.baseline import _infer_measure_type

        result = _infer_measure_type("real", aggregation="sum")
        assert result == "sum"
