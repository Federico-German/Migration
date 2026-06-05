"""Tests for parameter support in baseline.py and schemas.py (tasks 8.1, 8.3)."""
from tableau_migrate.agent.baseline import build_deterministic_baseline
from tableau_migrate.agent.schemas import EnrichedSemanticModel, FieldSchema
from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField


def _make_field(**kwargs) -> NormalizedField:
    defaults = dict(id="f1", name="sales", label="Sales", datatype="real")
    defaults.update(kwargs)
    return NormalizedField(**defaults)


def _make_param_field(**kwargs) -> NormalizedField:
    defaults = dict(
        id="p1",
        name="sales_threshold",
        label="Sales Threshold",
        datatype="integer",
        is_parameter=True,
        param_domain_type="range",
        param_default_value="500",
        param_range={"min": "0", "max": "10000"},
    )
    defaults.update(kwargs)
    return NormalizedField(**defaults)


def _make_ds(fields) -> NormalizedDatasource:
    return NormalizedDatasource(
        id="ds1",
        name="salesdata",
        label="Sales Data",
        fields=fields,
    )


# ---------------------------------------------------------------------------
# 8.1 Tests for build_deterministic_baseline() with parameters
# ---------------------------------------------------------------------------

class TestBaselineWithParameters:
    def test_parameter_fields_have_is_parameter_true(self):
        param = _make_param_field()
        ds = _make_ds([param])
        result = build_deterministic_baseline(ds)
        field_schemas = result["views"][0]["fields"]
        param_schemas = [f for f in field_schemas if f.get("is_parameter")]
        assert len(param_schemas) == 1
        fs = param_schemas[0]
        assert fs["is_parameter"] is True

    def test_parameter_field_has_param_type(self):
        param = _make_param_field(datatype="integer")
        ds = _make_ds([param])
        result = build_deterministic_baseline(ds)
        fs = result["views"][0]["fields"][0]
        assert fs.get("param_type") == "integer"

    def test_parameter_field_has_param_default(self):
        param = _make_param_field(param_default_value="500")
        ds = _make_ds([param])
        result = build_deterministic_baseline(ds)
        fs = result["views"][0]["fields"][0]
        assert fs.get("param_default") == "500"

    def test_parameter_field_has_param_allowed_values(self):
        param = _make_param_field(
            id="p2",
            name="select_region",
            label="Select Region",
            datatype="string",
            param_domain_type="list",
            param_default_value="East",
            param_allowed_values=["East", "West"],
            param_range=None,
        )
        ds = _make_ds([param])
        result = build_deterministic_baseline(ds)
        fs = result["views"][0]["fields"][0]
        assert fs.get("param_allowed_values") == ["East", "West"]

    def test_calculated_field_referencing_parameter_has_liquid_in_sql(self):
        param = _make_param_field()
        calc = NormalizedField(
            id="c1",
            name="above_below",
            label="Above Below",
            datatype="string",
            formula=(
                'IF [Sales] >= [Parameter 1] THEN "Above" ELSE "Below" END'
            ),
            referenced_fields=["[Parameter 1]"],
        )
        ds = _make_ds([param, calc])
        result = build_deterministic_baseline(
            ds, parameter_context={"[Parameter 1]": "sales_threshold"}
        )
        fields = result["views"][0]["fields"]
        calc_f = next(f for f in fields if f["name"] == "above_below")
        assert "{% parameter sales_threshold %}" in (calc_f.get("sql") or "")

    def test_output_validates_against_enriched_semantic_model(self):
        param = _make_param_field()
        ds = _make_ds([param])
        result = build_deterministic_baseline(ds)
        model = EnrichedSemanticModel.model_validate(result)
        assert len(model.views) == 1


# ---------------------------------------------------------------------------
# 8.3 Tests for FieldSchema parameter extensions
# ---------------------------------------------------------------------------

class TestFieldSchemaParameterExtensions:
    def _make_base_field_dict(self, **kwargs):
        base = dict(
            name="sales",
            original_name="Sales",
            lookml_type="dimension",
            datatype="real",
            sql="${TABLE}.sales",
            label="Sales",
            description=None,
            migration_risk="low",
            confidence=0.9,
            reasoning="dimension",
            needs_human_review=False,
            formula=None,
            primary_key=False,
            hidden=False,
            value_format_name=None,
            timeframes=None,
            measure_type=None,
            is_parameter=False,
            param_type=None,
            param_default=None,
            param_allowed_values=None,
        )
        base.update(kwargs)
        return base

    def test_is_parameter_field_exists_and_defaults_false(self):
        d = self._make_base_field_dict()
        fs = FieldSchema.model_validate(d)
        assert fs.is_parameter is False

    def test_param_type_field_exists(self):
        d = self._make_base_field_dict(is_parameter=True, param_type="integer")
        fs = FieldSchema.model_validate(d)
        assert fs.param_type == "integer"

    def test_param_default_field_exists(self):
        d = self._make_base_field_dict(
            is_parameter=True, param_type="integer", param_default="500"
        )
        fs = FieldSchema.model_validate(d)
        assert fs.param_default == "500"

    def test_param_allowed_values_field_exists(self):
        d = self._make_base_field_dict(
            is_parameter=True,
            param_type="string",
            param_allowed_values=["East", "West"],
        )
        fs = FieldSchema.model_validate(d)
        assert fs.param_allowed_values == ["East", "West"]

    def test_non_parameter_fields_have_none_param_fields(self):
        d = self._make_base_field_dict()
        fs = FieldSchema.model_validate(d)
        assert fs.param_type is None
        assert fs.param_default is None
        assert fs.param_allowed_values is None
