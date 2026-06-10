"""Tests for JoinInventory and NormalizedJoinRelationship models (TDD RED phase)."""
from __future__ import annotations

import pytest
from pydantic import ValidationError


class TestJoinInventoryModel:
    """1.1 RED: JoinInventory model — frozen, required fields, round-trip."""

    def test_join_inventory_required_fields(self):
        from tableau_migrate.inventory.models import JoinInventory

        j = JoinInventory(
            left_table="Opportunity",
            right_table="Account",
            join_type="left",
            on_clause="[Opportunity].[AccountId] = [Account].[Id]",
        )
        assert j.left_table == "Opportunity"
        assert j.right_table == "Account"
        assert j.join_type == "left"
        assert j.on_clause == "[Opportunity].[AccountId] = [Account].[Id]"

    def test_join_inventory_is_frozen(self):
        from tableau_migrate.inventory.models import JoinInventory

        j = JoinInventory(
            left_table="A", right_table="B", join_type="inner", on_clause=""
        )
        with pytest.raises((TypeError, ValidationError)):
            j.left_table = "X"  # type: ignore[misc]

    def test_join_inventory_round_trip(self):
        from tableau_migrate.inventory.models import JoinInventory

        j = JoinInventory(
            left_table="Opportunities",
            right_table="Owned By",
            join_type="left",
            on_clause="[Opportunities].[OwnerId] = [Owned By].[Id]",
        )
        dumped = j.model_dump()
        restored = JoinInventory.model_validate(dumped)
        assert restored == j

    def test_join_inventory_missing_required_raises(self):
        from tableau_migrate.inventory.models import JoinInventory

        with pytest.raises(ValidationError):
            JoinInventory(left_table="A", right_table="B", join_type="inner")  # type: ignore[call-arg]


class TestDatasourceInventoryNewFields:
    """1.3 RED: DatasourceInventory with joins + cols_map — default empty, backward-compatible."""

    def test_datasource_inventory_has_joins_default_empty(self):
        from tableau_migrate.inventory.models import DatasourceInventory

        ds = DatasourceInventory(name="test")
        assert ds.joins == []

    def test_datasource_inventory_has_cols_map_default_empty(self):
        from tableau_migrate.inventory.models import DatasourceInventory

        ds = DatasourceInventory(name="test")
        assert ds.cols_map == {}

    def test_datasource_inventory_with_joins_round_trip(self):
        from tableau_migrate.inventory.models import DatasourceInventory, JoinInventory

        j = JoinInventory(
            left_table="Opportunity",
            right_table="Account",
            join_type="inner",
            on_clause="[Opportunity].[AccountId] = [Account].[Id]",
        )
        ds = DatasourceInventory(name="test", joins=[j], cols_map={"Account Fax": "Account"})
        dumped = ds.model_dump()
        restored = DatasourceInventory.model_validate(dumped)
        assert restored == ds

    def test_datasource_inventory_backward_compatible_no_joins(self):
        from tableau_migrate.inventory.models import DatasourceInventory

        ds = DatasourceInventory(name="legacy")
        dumped = ds.model_dump()
        restored = DatasourceInventory.model_validate(dumped)
        assert restored.joins == []
        assert restored.cols_map == {}


class TestNormalizedJoinRelationshipModel:
    """1.5 RED: NormalizedJoinRelationship model and NormalizedDatasource.source_table."""

    def test_normalized_join_relationship_required_fields(self):
        from tableau_migrate.semantic.models import NormalizedJoinRelationship

        r = NormalizedJoinRelationship(
            left_view="opportunities",
            right_view="account",
            join_type="left",
            relationship="many_to_one",
            sql_on="${opportunities.account_id} = ${account.id}",
        )
        assert r.left_view == "opportunities"
        assert r.right_view == "account"
        assert r.join_type == "left"
        assert r.relationship == "many_to_one"
        assert r.sql_on == "${opportunities.account_id} = ${account.id}"

    def test_normalized_join_relationship_is_frozen(self):
        from tableau_migrate.semantic.models import NormalizedJoinRelationship

        r = NormalizedJoinRelationship(
            left_view="a", right_view="b", join_type="inner",
            relationship="many_to_one", sql_on="",
        )
        with pytest.raises((TypeError, ValidationError)):
            r.left_view = "x"  # type: ignore[misc]

    def test_normalized_join_relationship_round_trip(self):
        from tableau_migrate.semantic.models import NormalizedJoinRelationship

        r = NormalizedJoinRelationship(
            left_view="opportunities",
            right_view="owned_by",
            join_type="left",
            relationship="many_to_one",
            sql_on="${opportunities.owner_id} = ${owned_by.id}",
        )
        assert NormalizedJoinRelationship.model_validate(r.model_dump()) == r

    def test_normalized_datasource_has_source_table_none_by_default(self):
        from tableau_migrate.semantic.models import NormalizedDatasource

        ds = NormalizedDatasource(id="x", name="test", label="Test")
        assert ds.source_table is None

    def test_normalized_datasource_source_table_can_be_set(self):
        from tableau_migrate.semantic.models import NormalizedDatasource

        ds = NormalizedDatasource(
            id="x", name="opportunities", label="Opportunities",
            source_table="Opportunities",
        )
        assert ds.source_table == "Opportunities"

    def test_normalized_semantic_layer_has_join_relationships_default_empty(self):
        from tableau_migrate.semantic.models import NormalizedSemanticLayer

        layer = NormalizedSemanticLayer(id="x", name="test", label="Test")
        assert layer.join_relationships == []

    def test_normalized_semantic_layer_with_join_relationships(self):
        from tableau_migrate.semantic.models import (
            NormalizedJoinRelationship,
            NormalizedSemanticLayer,
        )

        r = NormalizedJoinRelationship(
            left_view="opportunities",
            right_view="account",
            join_type="left",
            relationship="many_to_one",
            sql_on="${opportunities.account_id} = ${account.id}",
        )
        layer = NormalizedSemanticLayer(
            id="x", name="test", label="Test", join_relationships=[r]
        )
        assert len(layer.join_relationships) == 1
        assert layer.join_relationships[0].right_view == "account"
