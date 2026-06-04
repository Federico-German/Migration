"""Tests for EnrichedSemanticModel Pydantic schemas (Task 18.1)."""
import pytest
from pydantic import ValidationError


class TestFieldSchema:
    """18.1.1 — FieldSchema has all 17 fields, lookml_type enum, confidence bounded."""

    def test_field_schema_all_required_fields_present(self):
        from tableau_migrate.agent.schemas import FieldSchema
        f = FieldSchema(
            name="order_id",
            original_name="[Order ID]",
            lookml_type="dimension",
            datatype="string",
            sql="${TABLE}.order_id",
            label="Order ID",
            description="Unique order identifier",
            migration_risk="low",
            confidence=0.95,
            reasoning="Standard string column.",
            needs_human_review=False,
            formula=None,
            primary_key=False,
            hidden=False,
            value_format_name=None,
            timeframes=None,
            measure_type=None,
        )
        assert f.name == "order_id"
        assert f.original_name == "[Order ID]"
        assert f.lookml_type == "dimension"
        assert f.confidence == 0.95

    def test_lookml_type_valid_enum_values(self):
        from tableau_migrate.agent.schemas import FieldSchema
        for valid in ("dimension", "measure", "dimension_group", "derived_table", "unsupported"):
            f = FieldSchema(
                name="x", original_name="x", lookml_type=valid,
                datatype="string", sql=None, label="X",
                description=None, migration_risk="low",
                confidence=0.9, reasoning="test",
                needs_human_review=False, formula=None,
                primary_key=False, hidden=False,
                value_format_name=None, timeframes=None, measure_type=None,
            )
            assert f.lookml_type == valid

    def test_lookml_type_invalid_raises(self):
        from tableau_migrate.agent.schemas import FieldSchema
        with pytest.raises(ValidationError):
            FieldSchema(
                name="x", original_name="x", lookml_type="bogus_type",
                datatype="string", sql=None, label="X",
                description=None, migration_risk="low",
                confidence=0.9, reasoning="test",
                needs_human_review=False, formula=None,
                primary_key=False, hidden=False,
                value_format_name=None, timeframes=None, measure_type=None,
            )

    def test_confidence_must_be_between_0_and_1(self):
        from tableau_migrate.agent.schemas import FieldSchema
        with pytest.raises(ValidationError):
            FieldSchema(
                name="x", original_name="x", lookml_type="dimension",
                datatype="string", sql=None, label="X",
                description=None, migration_risk="low",
                confidence=1.5, reasoning="test",
                needs_human_review=False, formula=None,
                primary_key=False, hidden=False,
                value_format_name=None, timeframes=None, measure_type=None,
            )

    def test_confidence_below_zero_raises(self):
        from tableau_migrate.agent.schemas import FieldSchema
        with pytest.raises(ValidationError):
            FieldSchema(
                name="x", original_name="x", lookml_type="dimension",
                datatype="string", sql=None, label="X",
                description=None, migration_risk="low",
                confidence=-0.1, reasoning="test",
                needs_human_review=False, formula=None,
                primary_key=False, hidden=False,
                value_format_name=None, timeframes=None, measure_type=None,
            )

    def test_measure_type_optional(self):
        from tableau_migrate.agent.schemas import FieldSchema
        f = FieldSchema(
            name="total_sales", original_name="[Sales]", lookml_type="measure",
            datatype="real", sql="${TABLE}.sales", label="Total Sales",
            description=None, migration_risk="low",
            confidence=0.95, reasoning="aggregate",
            needs_human_review=False, formula=None,
            primary_key=False, hidden=False,
            value_format_name=None, timeframes=None, measure_type="sum",
        )
        assert f.measure_type == "sum"

        f2 = FieldSchema(
            name="order_id", original_name="[Order ID]", lookml_type="dimension",
            datatype="string", sql="${TABLE}.order_id", label="Order ID",
            description=None, migration_risk="low",
            confidence=0.95, reasoning="plain column",
            needs_human_review=False, formula=None,
            primary_key=False, hidden=False,
            value_format_name=None, timeframes=None, measure_type=None,
        )
        assert f2.measure_type is None


class TestViewSchema:
    """18.1.2 — ViewSchema has name, source_datasource, fields list."""

    def test_view_schema_basic(self):
        from tableau_migrate.agent.schemas import FieldSchema, ViewSchema
        field = FieldSchema(
            name="order_id", original_name="[Order ID]", lookml_type="dimension",
            datatype="string", sql="${TABLE}.order_id", label="Order ID",
            description=None, migration_risk="low", confidence=0.95,
            reasoning="plain", needs_human_review=False, formula=None,
            primary_key=True, hidden=False, value_format_name=None,
            timeframes=None, measure_type=None,
        )
        view = ViewSchema(
            name="orders",
            source_datasource="Sample - Superstore",
            fields=[field],
        )
        assert view.name == "orders"
        assert view.source_datasource == "Sample - Superstore"
        assert len(view.fields) == 1

    def test_view_fields_is_list_of_field_schema(self):
        from tableau_migrate.agent.schemas import FieldSchema, ViewSchema
        view = ViewSchema(name="v", source_datasource="ds", fields=[])
        assert isinstance(view.fields, list)


class TestRelationshipSchema:
    """18.1.3 — RelationshipSchema fields and confidence."""

    def test_relationship_schema_basic(self):
        from tableau_migrate.agent.schemas import RelationshipSchema
        rel = RelationshipSchema(
            left_view="orders",
            right_view="customers",
            join_field="customer_id",
            relationship="many_to_one",
            confidence=0.85,
            reasoning="Shared customer_id key.",
        )
        assert rel.left_view == "orders"
        assert rel.right_view == "customers"
        assert rel.confidence == 0.85

    def test_relationship_confidence_bounded(self):
        from tableau_migrate.agent.schemas import RelationshipSchema
        with pytest.raises(ValidationError):
            RelationshipSchema(
                left_view="a", right_view="b",
                join_field="id", relationship="many_to_one",
                confidence=2.0, reasoning="test",
            )


class TestEnrichedSemanticModel:
    """18.1.4 — EnrichedSemanticModel: views, relationships, warnings; model_dump serializes enums."""

    def test_enriched_model_basic(self):
        from tableau_migrate.agent.schemas import EnrichedSemanticModel, ViewSchema
        model = EnrichedSemanticModel(
            views=[ViewSchema(name="orders", source_datasource="ds", fields=[])],
            relationships=[],
            warnings=[],
        )
        assert len(model.views) == 1
        assert model.relationships == []
        assert model.warnings == []

    def test_model_dump_serializes_lookml_type_as_string(self):
        from tableau_migrate.agent.schemas import EnrichedSemanticModel, FieldSchema, ViewSchema
        field = FieldSchema(
            name="order_id", original_name="[Order ID]", lookml_type="dimension",
            datatype="string", sql=None, label="Order ID",
            description=None, migration_risk="low", confidence=0.9,
            reasoning="plain", needs_human_review=False, formula=None,
            primary_key=False, hidden=False, value_format_name=None,
            timeframes=None, measure_type=None,
        )
        view = ViewSchema(name="orders", source_datasource="ds", fields=[field])
        model = EnrichedSemanticModel(views=[view], relationships=[], warnings=[])
        dumped = model.model_dump()
        field_dump = dumped["views"][0]["fields"][0]
        assert isinstance(field_dump["lookml_type"], str)
        assert field_dump["lookml_type"] == "dimension"

    def test_warnings_is_list(self):
        from tableau_migrate.agent.schemas import EnrichedSemanticModel
        model = EnrichedSemanticModel(views=[], relationships=[], warnings=["some warning"])
        assert isinstance(model.warnings, list)
        assert model.warnings[0] == "some warning"
