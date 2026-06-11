"""Tests for the deterministic baseline builder (agent/baseline.py)."""
from __future__ import annotations

# ---------------------------------------------------------------------------
# Section 1: Category-to-LookML mapping table
# ---------------------------------------------------------------------------


class TestCategoryToLookmlMap:
    """Task 1.1: Cover all ClassificationResult.category values."""

    def test_dimension_maps_to_dimension(self):
        from tableau_migrate.agent.baseline import CATEGORY_TO_LOOKML_MAP
        assert CATEGORY_TO_LOOKML_MAP["dimension"]["lookml_type"] == "dimension"

    def test_measure_maps_to_measure(self):
        from tableau_migrate.agent.baseline import CATEGORY_TO_LOOKML_MAP
        assert CATEGORY_TO_LOOKML_MAP["measure"]["lookml_type"] == "measure"

    def test_date_dimension_group_maps_to_dimension_group(self):
        from tableau_migrate.agent.baseline import CATEGORY_TO_LOOKML_MAP
        assert CATEGORY_TO_LOOKML_MAP["date_dimension_group"]["lookml_type"] == "dimension_group"

    def test_calculated_dimension_maps_to_dimension(self):
        from tableau_migrate.agent.baseline import CATEGORY_TO_LOOKML_MAP
        assert CATEGORY_TO_LOOKML_MAP["calculated_dimension"]["lookml_type"] == "dimension"

    def test_calculated_measure_maps_to_measure(self):
        from tableau_migrate.agent.baseline import CATEGORY_TO_LOOKML_MAP
        assert CATEGORY_TO_LOOKML_MAP["calculated_measure"]["lookml_type"] == "measure"

    def test_unsupported_maps_to_unsupported(self):
        from tableau_migrate.agent.baseline import CATEGORY_TO_LOOKML_MAP
        assert CATEGORY_TO_LOOKML_MAP["unsupported"]["lookml_type"] == "unsupported"

    def test_needs_human_review_maps_to_dimension(self):
        from tableau_migrate.agent.baseline import CATEGORY_TO_LOOKML_MAP
        assert CATEGORY_TO_LOOKML_MAP["needs_human_review"]["lookml_type"] == "dimension"

    def test_all_documented_categories_have_entries(self):
        from tableau_migrate.agent.baseline import CATEGORY_TO_LOOKML_MAP
        expected = {
            "dimension", "measure", "date_dimension_group",
            "calculated_dimension", "calculated_measure",
            "unsupported", "needs_human_review",
        }
        assert expected.issubset(set(CATEGORY_TO_LOOKML_MAP.keys()))


# ---------------------------------------------------------------------------
# Option A fix: count measures must have sql=None in field dict
# ---------------------------------------------------------------------------

class TestCountMeasureSqlCleared:
    """sql must be None for measure_type=count to prevent LLM confusion."""

    def _build_count_field(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        from tableau_migrate.semantic.models import (
            NormalizedDatasource,
            NormalizedField,
        )
        ds = NormalizedDatasource(
            id="ds-1",
            name="customers",
            label="Customers",
            fields=[
                NormalizedField(
                    id="f-1",
                    name="customers_count",
                    label="Customers Count",
                    datatype="integer",
                    role="measure",
                ),
            ],
        )
        result = build_deterministic_baseline(ds)
        view = result["views"][0]
        return next(
            f for f in view["fields"] if "count" in f["name"].lower()
        )

    def test_count_measure_sql_is_none(self):
        """A measure with measure_type=count must have sql=None."""
        field = self._build_count_field()
        assert field["measure_type"] == "count"
        assert field["sql"] is None, (
            f"Expected sql=None for count measure, got {field['sql']!r}"
        )

    def test_sum_measure_sql_is_preserved(self):
        """A measure with measure_type=sum must retain its sql expression."""
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        from tableau_migrate.semantic.models import (
            NormalizedDatasource,
            NormalizedField,
        )
        ds = NormalizedDatasource(
            id="ds-1",
            name="orders",
            label="Orders",
            fields=[
                NormalizedField(
                    id="f-1",
                    name="orders_value",
                    label="Orders Value",
                    datatype="real",
                    role="measure",
                ),
            ],
        )
        result = build_deterministic_baseline(ds)
        view = result["views"][0]
        field = next(
            f for f in view["fields"] if "value" in f["name"].lower()
        )
        assert field["measure_type"] == "sum"
        assert field["sql"] is not None


# ---------------------------------------------------------------------------
# String-returning formula with aggregate SQL must be unsupported
# (prevents LookML dimension: with SUM/COUNT in sql: → retry loop)
# ---------------------------------------------------------------------------

class TestStringAggDimensionUnsupported:
    """A string-typed calc field containing aggregates must be unsupported."""

    def _build_is_profitable_field(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        from tableau_migrate.semantic.models import (
            NormalizedDatasource,
            NormalizedField,
        )
        ds = NormalizedDatasource(
            id="ds-1",
            name="sales_analytics",
            label="Sales Analytics",
            fields=[
                NormalizedField(
                    id="f-1",
                    name="is_profitable",
                    label="Is Profitable",
                    datatype="string",
                    role="dimension",
                    formula=(
                        'IF SUM([Profit]) > 0 THEN "Yes" ELSE "No" END'
                    ),
                ),
            ],
        )
        result = build_deterministic_baseline(ds)
        view = result["views"][0]
        return next(
            f for f in view["fields"]
            if f["name"] == "is_profitable"
        )

    def test_string_agg_dimension_is_unsupported(self):
        """String calc with aggregate SQL → lookml_type=unsupported."""
        field = self._build_is_profitable_field()
        assert field["lookml_type"] == "unsupported", (
            f"Expected unsupported, got {field['lookml_type']!r}"
        )

    def test_string_agg_dimension_needs_human_review(self):
        """String calc with aggregate SQL → needs_human_review=True."""
        field = self._build_is_profitable_field()
        assert field["needs_human_review"] is True

    def test_string_agg_dimension_migration_risk_high(self):
        """String calc with aggregate SQL → migration_risk=high."""
        field = self._build_is_profitable_field()
        assert field["migration_risk"] == "high"

    def test_numeric_agg_dimension_still_promoted_to_measure(self):
        """Numeric calc with aggregate SQL is still promoted to measure."""
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        from tableau_migrate.semantic.models import (
            NormalizedDatasource,
            NormalizedField,
        )
        ds = NormalizedDatasource(
            id="ds-1",
            name="orders",
            label="Orders",
            fields=[
                NormalizedField(
                    id="f-1",
                    name="profit_ratio",
                    label="Profit Ratio",
                    datatype="real",
                    role="dimension",
                    formula="SUM([Profit]) / SUM([Sales])",
                ),
            ],
        )
        result = build_deterministic_baseline(ds)
        view = result["views"][0]
        field = next(
            f for f in view["fields"]
            if f["name"] == "profit_ratio"
        )
        assert field["lookml_type"] == "measure"


class TestInferMeasureType:
    """Task 1.1: measure_type inference from datatype."""

    def test_integer_returns_sum(self):
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type("integer") == "sum"

    def test_real_returns_sum(self):
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type("real") == "sum"

    def test_string_returns_count_distinct(self):
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type("string") == "count_distinct"

    def test_unknown_datatype_defaults_to_sum(self):
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type("blob") == "sum"

    def test_none_datatype_defaults_to_sum(self):
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(None) == "sum"


class TestUnknownCategoryDefault:
    """Task 1.1: unknown category defaults safely."""

    def test_unknown_category_returns_dimension_with_review(self):
        from tableau_migrate.agent.baseline import map_category_to_lookml
        result = map_category_to_lookml("totally_unknown", "string")
        assert result["lookml_type"] == "dimension"
        assert result["needs_human_review"] is True


# ---------------------------------------------------------------------------
# Section 2: Rehydrate datasource from raw dict
# ---------------------------------------------------------------------------


class TestRehydrateDatasource:
    """Task 1.3: round-trip DatasourceInventory via model_dump/validate."""

    def _make_ds_dict(self, **overrides):
        base = {
            "name": "Sample - Superstore",
            "caption": "Superstore",
            "connection_class": "postgres",
            "dbname": "analytics",
            "server": "db.example.com",
            "fields": [
                {"name": "[Order ID]", "datatype": "string",
                 "role": "dimension"},
                {"name": "[Sales]", "datatype": "real",
                 "role": "measure"},
            ],
            "calculated_fields": [
                {
                    "name": "[Profit Ratio]",
                    "formula": "SUM([Profit]) / SUM([Sales])",
                    "datatype": "real",
                    "role": "measure",
                    "referenced_fields": ["[Profit]", "[Sales]"],
                }
            ],
        }
        base.update(overrides)
        return base

    def test_round_trip_preserves_fields(self):
        from tableau_migrate.agent.baseline import (
            _rehydrate_datasource,
        )
        ds_dict = self._make_ds_dict()
        result = _rehydrate_datasource(ds_dict)
        assert len(result.fields) == 2
        assert len(result.calculated_fields) == 1

    def test_round_trip_preserves_metadata(self):
        from tableau_migrate.agent.baseline import (
            _rehydrate_datasource,
        )
        ds_dict = self._make_ds_dict()
        result = _rehydrate_datasource(ds_dict)
        assert result.name == "Sample - Superstore"
        assert result.connection_class == "postgres"

    def test_round_trip_preserves_calculated_formula(self):
        from tableau_migrate.agent.baseline import (
            _rehydrate_datasource,
        )
        ds_dict = self._make_ds_dict()
        result = _rehydrate_datasource(ds_dict)
        assert result.calculated_fields[0].formula == (
            "SUM([Profit]) / SUM([Sales])"
        )

    def test_redacted_fields_do_not_break(self):
        from tableau_migrate.agent.baseline import (
            _rehydrate_datasource,
        )
        ds_dict = self._make_ds_dict(
            server="[REDACTED]",
            dbname="[REDACTED]",
        )
        result = _rehydrate_datasource(ds_dict)
        assert result.server == "[REDACTED]"
        assert result.dbname == "[REDACTED]"

    def test_missing_optional_fields_ok(self):
        from tableau_migrate.agent.baseline import (
            _rehydrate_datasource,
        )
        ds_dict = {
            "name": "minimal",
            "fields": [],
            "calculated_fields": [],
        }
        result = _rehydrate_datasource(ds_dict)
        assert result.name == "minimal"
        assert result.server is None


# ---------------------------------------------------------------------------
# Section 3: build_deterministic_baseline()
# ---------------------------------------------------------------------------


def _ds_with_fields(fields, calc_fields=None):
    """Helper: build a NormalizedDatasource from raw field dicts."""
    from tableau_migrate.inventory.models import WorkbookInventory
    from tableau_migrate.semantic.normalize import normalize_inventory

    raw_ds = {
        "name": "TestDS",
        "caption": "Test Data Source",
        "connection_class": "postgres",
        "fields": fields,
        "calculated_fields": calc_fields or [],
    }
    wb = WorkbookInventory.model_validate({
        "workbook_name": "test",
        "datasources": [raw_ds],
    })
    normalized = normalize_inventory(wb)
    return normalized.datasources[0]


class TestBaselinePlainFields:
    """Task 1.5: plain fields — string, integer, boolean dims; measures."""

    def test_string_dimension(self):
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )
        ds = _ds_with_fields([
            {"name": "[City]", "datatype": "string",
             "role": "dimension"},
        ])
        result = build_deterministic_baseline(ds)
        fields = result["views"][0]["fields"]
        assert len(fields) == 1
        f = fields[0]
        assert f["lookml_type"] == "dimension"
        assert f["datatype"] == "string"
        assert f["confidence"] >= 0.85

    def test_integer_dimension(self):
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )
        ds = _ds_with_fields([
            {"name": "[Zip Code]", "datatype": "integer",
             "role": "dimension"},
        ])
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        assert f["lookml_type"] == "dimension"

    def test_boolean_dimension(self):
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )
        ds = _ds_with_fields([
            {"name": "[Is Active]", "datatype": "boolean",
             "role": "dimension"},
        ])
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        assert f["lookml_type"] == "dimension"

    def test_measure_field(self):
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )
        ds = _ds_with_fields([
            {"name": "[Sales]", "datatype": "real",
             "role": "measure"},
        ])
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        assert f["lookml_type"] == "measure"
        assert f["measure_type"] == "sum"

    def test_names_are_snake_case(self):
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )
        ds = _ds_with_fields([
            {"name": "[Order ID]", "datatype": "string",
             "role": "dimension"},
        ])
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        assert f["name"] == "order_id"
        assert f["original_name"] == "Order ID"


class TestBaselineDateFields:
    """Task 1.5: date/datetime → dimension_group + timeframes."""

    def test_date_produces_dimension_group(self):
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )
        ds = _ds_with_fields([
            {"name": "[Order Date]", "datatype": "date",
             "role": "dimension"},
        ])
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        assert f["lookml_type"] == "dimension_group"
        assert f["timeframes"] is not None
        assert "date" in f["timeframes"]
        assert "year" in f["timeframes"]

    def test_datetime_produces_dimension_group(self):
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )
        ds = _ds_with_fields([
            {"name": "[Created At]", "datatype": "datetime",
             "role": "dimension"},
        ])
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        assert f["lookml_type"] == "dimension_group"


class TestBaselineCalculatedFields:
    """Task 1.5: supported → sql, unsupported → flagged."""

    def test_supported_formula_has_sql(self):
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )
        ds = _ds_with_fields(
            fields=[],
            calc_fields=[{
                "name": "[Profit Ratio]",
                "formula": "SUM([Profit]) / SUM([Sales])",
                "datatype": "real",
                "role": "measure",
            }],
        )
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        assert f["sql"] is not None
        assert f["formula"] == "SUM([Profit]) / SUM([Sales])"

    def test_unsupported_formula_flagged(self):
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )
        ds = _ds_with_fields(
            fields=[],
            calc_fields=[{
                "name": "[Running Total]",
                "formula": "RUNNING_TOTAL(SUM([Sales]))",
                "datatype": "real",
                "role": "measure",
            }],
        )
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        assert f["lookml_type"] == "unsupported"
        assert f["migration_risk"] == "high"
        assert f["needs_human_review"] is True


class TestBaselineMixedDatasource:
    """Task 1.5: mixed datasource produces valid EnrichedSemanticModel."""

    def test_mixed_validates_as_enriched_model(self):
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )
        from tableau_migrate.agent.schemas import (
            EnrichedSemanticModel,
        )
        ds = _ds_with_fields(
            fields=[
                {"name": "[City]", "datatype": "string",
                 "role": "dimension"},
                {"name": "[Sales]", "datatype": "real",
                 "role": "measure"},
                {"name": "[Order Date]", "datatype": "date",
                 "role": "dimension"},
            ],
            calc_fields=[{
                "name": "[Profit Ratio]",
                "formula": "SUM([Profit]) / SUM([Sales])",
                "datatype": "real",
                "role": "measure",
            }],
        )
        result = build_deterministic_baseline(ds)
        # Must validate without error
        model = EnrichedSemanticModel(**result)
        assert len(model.views) == 1
        assert len(model.views[0].fields) == 4

    def test_view_has_source_datasource(self):
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )
        ds = _ds_with_fields([
            {"name": "[City]", "datatype": "string",
             "role": "dimension"},
        ])
        result = build_deterministic_baseline(ds)
        assert result["views"][0]["source_datasource"] == "Test Data Source"


class TestBaselineAcceptsNormalizedDatasource:
    """Task 3.1: build_deterministic_baseline accepts NormalizedDatasource."""

    def _make_normalized_ds(self, fields=None, **overrides):
        from tableau_migrate.semantic.models import (
            NormalizedDatasource,
            NormalizedField,
        )
        from tableau_migrate.semantic.normalize import generate_id
        ds_id = generate_id("datasource", "test_ds")
        norm_fields = []
        for f in (fields or []):
            fid = generate_id("field", f["name"], ds_id)
            norm_fields.append(NormalizedField(
                id=fid,
                name=f["name"],
                label=f.get("label", f["name"]),
                datatype=f.get("datatype"),
                role=f.get("role"),
                formula=f.get("formula"),
                referenced_fields=f.get("referenced_fields", []),
            ))
        base = dict(
            id=ds_id,
            name="test_ds",
            label="Test DS",
            fields=norm_fields,
        )
        base.update(overrides)
        return NormalizedDatasource(**base)

    def test_accepts_normalized_datasource_instance(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = self._make_normalized_ds(fields=[
            {"name": "order_id", "label": "Order ID",
             "datatype": "string", "role": "dimension"},
        ])
        result = build_deterministic_baseline(ds)
        assert "views" in result
        assert len(result["views"]) == 1

    def test_stable_normalized_names_preserved(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = self._make_normalized_ds(fields=[
            {"name": "order_id", "label": "Order ID",
             "datatype": "string", "role": "dimension"},
            {"name": "total_sales", "label": "Total Sales",
             "datatype": "real", "role": "measure"},
        ])
        result = build_deterministic_baseline(ds)
        fields = result["views"][0]["fields"]
        names = [f["name"] for f in fields]
        assert "order_id" in names
        assert "total_sales" in names

    def test_correct_field_count(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = self._make_normalized_ds(fields=[
            {"name": "city", "datatype": "string", "role": "dimension"},
            {"name": "sales", "datatype": "real", "role": "measure"},
            {"name": "order_date", "datatype": "date", "role": "dimension"},
        ])
        result = build_deterministic_baseline(ds)
        assert len(result["views"][0]["fields"]) == 3

    def test_no_re_normalization_occurs(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = self._make_normalized_ds(fields=[
            {"name": "already_snake_case", "label": "Already Snake Case",
             "datatype": "string", "role": "dimension"},
        ])
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        assert f["name"] == "already_snake_case"

    def test_validates_as_enriched_semantic_model(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        from tableau_migrate.agent.schemas import EnrichedSemanticModel

        ds = self._make_normalized_ds(fields=[
            {"name": "city", "datatype": "string", "role": "dimension"},
            {"name": "profit_ratio", "label": "Profit Ratio",
             "datatype": "real", "role": "measure",
             "formula": "SUM([Profit]) / SUM([Sales])"},
        ])
        result = build_deterministic_baseline(ds)
        model = EnrichedSemanticModel(**result)
        assert len(model.views) == 1
        assert len(model.views[0].fields) == 2

    def test_calculated_field_with_formula(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = self._make_normalized_ds(fields=[
            {"name": "profit_ratio", "label": "Profit Ratio",
             "datatype": "real", "role": "measure",
             "formula": "SUM([Profit]) / SUM([Sales])"},
        ])
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        assert f["formula"] == "SUM([Profit]) / SUM([Sales])"
        assert f["sql"] is not None


# ---------------------------------------------------------------------------
# BUG-010  hierarchy passthrough in build_deterministic_baseline
# ---------------------------------------------------------------------------

class TestBaselineHierarchyPassthrough:
    """BUG-010: hierarchies from NormalizedDatasource are included in baseline output."""

    def _make_ds_with_hierarchies(self):
        from tableau_migrate.semantic.models import (
            NormalizedDatasource,
            NormalizedField,
            NormalizedHierarchy,
        )
        fields = [
            NormalizedField(id="f1", name="region", label="Region",
                            datatype="string", role="dimension"),
            NormalizedField(id="f2", name="state", label="State",
                            datatype="string", role="dimension"),
            NormalizedField(id="f3", name="sales", label="Sales",
                            datatype="real", role="measure"),
        ]
        hierarchies = [
            NormalizedHierarchy(name="location", label="Location", field_names=[
                                "region", "state"]),
        ]
        return NormalizedDatasource(
            id="ds_test", name="test_ds", label="Test DS",
            table_name="test_ds", fields=fields, hierarchies=hierarchies,
        )

    def test_baseline_includes_hierarchies_key(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = self._make_ds_with_hierarchies()
        result = build_deterministic_baseline(ds)

        assert "hierarchies" in result["views"][0]

    def test_baseline_hierarchies_has_correct_content(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = self._make_ds_with_hierarchies()
        result = build_deterministic_baseline(ds)

        hierarchies = result["views"][0]["hierarchies"]
        assert len(hierarchies) == 1
        assert hierarchies[0]["name"] == "location"
        assert hierarchies[0]["label"] == "Location"
        assert hierarchies[0]["field_names"] == ["region", "state"]

    def test_baseline_with_no_hierarchies_has_empty_list(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

        ds = NormalizedDatasource(
            id="ds_plain", name="plain", label="Plain",
            table_name="plain",
            fields=[NormalizedField(
                id="f1", name="sales", label="Sales", datatype="real", role="measure")],
        )
        result = build_deterministic_baseline(ds)

        assert result["views"][0].get("hierarchies", []) == []

    def test_view_schema_accepts_hierarchies(self):
        from tableau_migrate.agent.schemas import EnrichedSemanticModel
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = self._make_ds_with_hierarchies()
        result = build_deterministic_baseline(ds)

        model = EnrichedSemanticModel(**result)
        assert len(model.views) == 1
        assert len(model.views[0].hierarchies) == 1
        assert model.views[0].hierarchies[0].name == "location"


# ---------------------------------------------------------------------------
# Task 3.1 + 8.2: lod_expression → derived_table in baseline
# ---------------------------------------------------------------------------


class TestBaselineLodExpression:
    """Task 3.1: lod_expression fields map to derived_table with needs_human_review."""

    def test_lod_expression_in_category_map(self):
        from tableau_migrate.agent.baseline import CATEGORY_TO_LOOKML_MAP
        assert "lod_expression" in CATEGORY_TO_LOOKML_MAP

    def test_lod_expression_maps_to_derived_table(self):
        from tableau_migrate.agent.baseline import CATEGORY_TO_LOOKML_MAP
        assert CATEGORY_TO_LOOKML_MAP["lod_expression"]["lookml_type"] == "derived_table"

    def test_lod_expression_has_needs_human_review_true(self):
        from tableau_migrate.agent.baseline import CATEGORY_TO_LOOKML_MAP
        assert CATEGORY_TO_LOOKML_MAP["lod_expression"]["needs_human_review"] is True

    def test_map_category_to_lookml_lod_expression(self):
        from tableau_migrate.agent.baseline import map_category_to_lookml
        result = map_category_to_lookml("lod_expression")
        assert result["lookml_type"] == "derived_table"
        assert result["needs_human_review"] is True

    def test_baseline_simple_fixed_lod_reclassified_as_dimension(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

        field = NormalizedField(
            id="f_lod",
            name="customer_total_sales",
            label="Customer Total Sales",
            datatype="real",
            role="measure",
            formula="{FIXED [Customer ID] : SUM([Sales])}",
        )
        ds = NormalizedDatasource(
            id="ds_lod", name="lod_ds", label="LOD DS",
            table_name="lod_ds", fields=[field],
        )
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        # Simple FIXED LOD is deterministically translated → dimension
        assert f["lookml_type"] == "dimension"

    def test_baseline_simple_fixed_lod_no_human_review(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

        field = NormalizedField(
            id="f_lod",
            name="customer_total_sales",
            label="Customer Total Sales",
            datatype="real",
            role="measure",
            formula="{FIXED [Customer ID] : SUM([Sales])}",
        )
        ds = NormalizedDatasource(
            id="ds_lod", name="lod_ds", label="LOD DS",
            table_name="lod_ds", fields=[field],
        )
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        # Simple FIXED LOD is deterministically translated → no human review
        assert f["needs_human_review"] is False

    def test_baseline_lod_field_preserves_formula(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

        formula = "{FIXED [Customer ID] : SUM([Sales])}"
        field = NormalizedField(
            id="f_lod",
            name="customer_total_sales",
            label="Customer Total Sales",
            datatype="real",
            role="measure",
            formula=formula,
        )
        ds = NormalizedDatasource(
            id="ds_lod", name="lod_ds", label="LOD DS",
            table_name="lod_ds", fields=[field],
        )
        result = build_deterministic_baseline(ds)
        f = result["views"][0]["fields"][0]
        assert f["formula"] == formula

    def test_baseline_lod_validates_as_enriched_model(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        from tableau_migrate.agent.schemas import EnrichedSemanticModel
        from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

        field = NormalizedField(
            id="f_lod",
            name="customer_total_sales",
            label="Customer Total Sales",
            datatype="real",
            role="measure",
            formula="{FIXED [Customer ID] : SUM([Sales])}",
        )
        ds = NormalizedDatasource(
            id="ds_lod", name="lod_ds", label="LOD DS",
            table_name="lod_ds", fields=[field],
        )
        result = build_deterministic_baseline(ds)
        model = EnrichedSemanticModel(**result)
        # Simple FIXED LOD expands to 2 views (parent + derived table)
        assert len(model.views) == 2
        # Parent view has 1 field (the reclassified dimension)
        assert len(model.views[0].fields) == 1


class TestBaselineNoLlmCalls:
    """Task 1.5: zero LLM calls assertion."""

    def test_no_llm_calls(self):
        import tableau_migrate.classification.rules as rules_mod
        import tableau_migrate.calculations.translator as trans_mod
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )

        # Patch sentinels — if called, they'd raise
        original_rules = rules_mod._llm_provider
        original_trans = trans_mod._llm_provider
        try:
            sentinel = type(
                "FailOnCall", (),
                {"__getattr__": lambda s, n: (_ for _ in ()).throw(
                    AssertionError(f"LLM called: {n}")
                )},
            )()
            rules_mod._llm_provider = sentinel
            trans_mod._llm_provider = sentinel

            ds = _ds_with_fields(
                fields=[
                    {"name": "[City]", "datatype": "string",
                     "role": "dimension"},
                ],
                calc_fields=[{
                    "name": "[Profit Ratio]",
                    "formula": "SUM([Profit]) / SUM([Sales])",
                    "datatype": "real",
                    "role": "measure",
                }],
            )
            # Should complete without triggering sentinel
            build_deterministic_baseline(ds)
        finally:
            rules_mod._llm_provider = original_rules
            trans_mod._llm_provider = original_trans
