"""Tests for the deterministic FIXED LOD pre-pass in build_deterministic_baseline().

These tests verify that simple FIXED LOD fields are expanded into:
  - A derived-table ViewSchema (sql_table_name=None)
  - A RelationshipSchema joining parent to derived view
  - The original field reclassified as a dimension with confidence=1.0
"""
from __future__ import annotations

from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField


def _lod_field(formula: str, name: str = "lod_field") -> NormalizedField:
    return NormalizedField(
        id=f"f_{name}",
        name=name,
        label=name.replace("_", " ").title(),
        datatype="real",
        role="measure",
        formula=formula,
    )


def _make_ds(fields: list[NormalizedField], name: str = "orders") -> NormalizedDatasource:
    return NormalizedDatasource(
        id=f"ds_{name}",
        name=name,
        label=name.replace("_", " ").title(),
        table_name=name,
        fields=fields,
    )


# ---------------------------------------------------------------------------
# 5.1  Simple FIXED LOD → 2 views, 1 relationship, reclassified field
# ---------------------------------------------------------------------------


class TestSimpleFixedLodExpansion:
    """Simple FIXED LOD produces multi-view baseline output."""

    def _build(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        ds = _make_ds([_lod_field("{FIXED [Customer ID] : SUM([Sales])}")])
        return build_deterministic_baseline(ds)

    def test_two_views_in_output(self):
        result = self._build()
        assert len(result["views"]) == 2

    def test_parent_view_present(self):
        result = self._build()
        view_names = [v["name"] for v in result["views"]]
        assert "orders" in view_names

    def test_derived_table_view_present(self):
        result = self._build()
        derived = [v for v in result["views"]
                   if v.get("sql_table_name") is None]
        assert len(derived) == 1

    def test_relationship_emitted(self):
        result = self._build()
        assert len(result["relationships"]) == 1

    def test_relationship_left_view_is_parent(self):
        result = self._build()
        rel = result["relationships"][0]
        assert rel["left_view"] == "orders"

    def test_relationship_join_field(self):
        result = self._build()
        rel = result["relationships"][0]
        assert rel["join_field"] == "customer_id"

    def test_relationship_type_many_to_one(self):
        result = self._build()
        rel = result["relationships"][0]
        assert rel["relationship"] == "many_to_one"

    def test_original_field_reclassified_as_dimension(self):
        result = self._build()
        parent_view = next(v for v in result["views"] if v["name"] == "orders")
        field = parent_view["fields"][0]
        assert field["lookml_type"] == "dimension"

    def test_original_field_confidence_is_one(self):
        result = self._build()
        parent_view = next(v for v in result["views"] if v["name"] == "orders")
        field = parent_view["fields"][0]
        assert field["confidence"] == 1.0

    def test_original_field_not_needs_human_review(self):
        result = self._build()
        parent_view = next(v for v in result["views"] if v["name"] == "orders")
        field = parent_view["fields"][0]
        assert field["needs_human_review"] is False

    def test_original_field_sql_references_derived_view(self):
        result = self._build()
        parent_view = next(v for v in result["views"] if v["name"] == "orders")
        field = parent_view["fields"][0]
        assert field["sql"] is not None
        assert "${" in field["sql"]
        assert "total_sales" in field["sql"]


# ---------------------------------------------------------------------------
# 5.2  Non-matching LOD field unchanged (LLM path)
# ---------------------------------------------------------------------------


class TestEmbeddedLodUnchanged:
    """Embedded LOD (not a pure FIXED) retains derived_table / LLM path."""

    def test_embedded_lod_retains_derived_table(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        formula = "SUM([Sales]) / {FIXED [Region] : SUM([Sales])}"
        ds = _make_ds([_lod_field(formula)])
        result = build_deterministic_baseline(ds)
        parent_view = result["views"][0]
        field = parent_view["fields"][0]
        assert field["lookml_type"] == "derived_table"
        assert field["needs_human_review"] is True

    def test_embedded_lod_no_extra_views(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        formula = "SUM([Sales]) / {FIXED [Region] : SUM([Sales])}"
        ds = _make_ds([_lod_field(formula)])
        result = build_deterministic_baseline(ds)
        assert len(result["views"]) == 1

    def test_embedded_lod_no_relationships(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        formula = "SUM([Sales]) / {FIXED [Region] : SUM([Sales])}"
        ds = _make_ds([_lod_field(formula)])
        result = build_deterministic_baseline(ds)
        assert len(result["relationships"]) == 0


# ---------------------------------------------------------------------------
# 5.3  Multi-dimension FIXED → comma-separated join_field
# ---------------------------------------------------------------------------


class TestMultiDimensionFixedLod:
    """Multi-dimension FIXED LOD uses comma-separated join_field."""

    def test_join_field_comma_separated(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        formula = "{FIXED [Region], [Category] : SUM([Sales])}"
        ds = _make_ds([_lod_field(formula)])
        result = build_deterministic_baseline(ds)
        rel = result["relationships"][0]
        assert rel["join_field"] == "region, category"

    def test_derived_view_name_includes_both_dims(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        formula = "{FIXED [Region], [Category] : SUM([Sales])}"
        ds = _make_ds([_lod_field(formula)])
        result = build_deterministic_baseline(ds)
        derived = next(v for v in result["views"]
                       if v.get("sql_table_name") is None)
        assert "region" in derived["name"]
        assert "category" in derived["name"]


# ---------------------------------------------------------------------------
# 5.4  Derived-table view has correct fields (dim + agg, primary_key on dim)
# ---------------------------------------------------------------------------


class TestDerivedTableViewFields:
    """Derived-table view has the correct field structure."""

    def _get_derived_view(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        formula = "{FIXED [Customer ID] : SUM([Sales])}"
        ds = _make_ds([_lod_field(formula)])
        result = build_deterministic_baseline(ds)
        return next(v for v in result["views"] if v.get("sql_table_name") is None)

    def test_derived_view_has_two_fields(self):
        view = self._get_derived_view()
        assert len(view["fields"]) == 2

    def test_derived_view_has_dimension_field(self):
        view = self._get_derived_view()
        names = [f["name"] for f in view["fields"]]
        assert "customer_id" in names

    def test_derived_view_has_aggregate_field(self):
        view = self._get_derived_view()
        names = [f["name"] for f in view["fields"]]
        assert "total_sales" in names

    def test_derived_view_join_dim_has_primary_key(self):
        view = self._get_derived_view()
        dim_field = next(f for f in view["fields"]
                         if f["name"] == "customer_id")
        assert dim_field["primary_key"] is True

    def test_derived_view_sql_table_name_is_none(self):
        view = self._get_derived_view()
        assert view["sql_table_name"] is None


# ---------------------------------------------------------------------------
# 5.5  Baseline validates as EnrichedSemanticModel
# ---------------------------------------------------------------------------


class TestBaselineWithLodValidatesSchema:
    """Output validates against EnrichedSemanticModel when FIXED LODs present."""

    def test_enriched_semantic_model_validates(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        from tableau_migrate.agent.schemas import EnrichedSemanticModel

        ds = _make_ds([
            NormalizedField(
                id="f_dim", name="region", label="Region",
                datatype="string", role="dimension",
            ),
            _lod_field(
                "{FIXED [Customer ID] : SUM([Sales])}", "customer_total"),
        ])
        result = build_deterministic_baseline(ds)
        model = EnrichedSemanticModel(**result)
        assert len(model.views) == 2
        assert len(model.relationships) == 1


# ---------------------------------------------------------------------------
# 5.6  Multiple FIXED LODs → multiple derived views and relationships
# ---------------------------------------------------------------------------


class TestMultipleFixedLods:
    """Multiple simple FIXED LODs each get their own derived view + relationship."""

    def _build(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        ds = _make_ds([
            _lod_field("{FIXED [Customer ID] : SUM([Sales])}", "lod_1"),
            _lod_field("{FIXED [Region] : AVG([Profit])}", "lod_2"),
        ])
        return build_deterministic_baseline(ds)

    def test_three_views_total(self):
        result = self._build()
        assert len(result["views"]) == 3

    def test_two_relationships(self):
        result = self._build()
        assert len(result["relationships"]) == 2

    def test_both_derived_views_have_no_sql_table_name(self):
        result = self._build()
        derived = [v for v in result["views"]
                   if v.get("sql_table_name") is None]
        assert len(derived) == 2

    def test_parent_view_fields_both_reclassified(self):
        result = self._build()
        parent_view = next(v for v in result["views"] if v["name"] == "orders")
        assert all(f["lookml_type"] ==
                   "dimension" for f in parent_view["fields"])
