"""Tests for normalization multi-table splitting helpers (TDD RED phase)."""
from __future__ import annotations

from tableau_migrate.inventory.models import JoinInventory


def _make_joins(pairs: list[tuple[str, str, str]]) -> list[JoinInventory]:
    """Helper: create JoinInventory list from (left, right, type) tuples."""
    return [
        JoinInventory(
            left_table=left,
            right_table=right,
            join_type=jtype,
            on_clause=f"[{left}].[id] = [{right}].[{left.lower()}_id]",
        )
        for left, right, jtype in pairs
    ]


class TestResolveFieldOwner:
    """3.1 RED: _resolve_field_owner() — three-tier resolution."""

    def test_resolves_via_cols_map(self):
        from tableau_migrate.semantic.normalize import _resolve_field_owner

        cols_map = {"Account Fax": "Account"}
        table_names = ["Opportunities", "Account"]
        owner = _resolve_field_owner(
            field_name="[Account Fax]",
            field_label="Account Fax",
            cols_map=cols_map,
            table_names=table_names,
            primary_table="Opportunities",
            warnings=[],
        )
        assert owner == "Account"

    def test_resolves_via_bracket_qualified_name(self):
        from tableau_migrate.semantic.normalize import _resolve_field_owner

        owner = _resolve_field_owner(
            field_name="[Opportunity].[StageName]",
            field_label="StageName",
            cols_map={},
            table_names=["Opportunity", "Account"],
            primary_table="Opportunity",
            warnings=[],
        )
        assert owner == "Opportunity"

    def test_fallback_to_primary_when_unresolvable(self):
        from tableau_migrate.semantic.normalize import _resolve_field_owner

        warnings: list[str] = []
        owner = _resolve_field_owner(
            field_name="[SomeField]",
            field_label="SomeField",
            cols_map={},
            table_names=["Opportunity", "Account"],
            primary_table="Opportunity",
            warnings=warnings,
        )
        assert owner == "Opportunity"
        assert len(warnings) == 1

    def test_warning_emitted_on_fallback(self):
        from tableau_migrate.semantic.normalize import _resolve_field_owner

        warnings: list[str] = []
        _resolve_field_owner(
            field_name="[Unknown]",
            field_label="Unknown",
            cols_map={},
            table_names=["A", "B"],
            primary_table="A",
            warnings=warnings,
        )
        assert any("fallback" in w.lower() or "unresolvable" in w.lower()
                   for w in warnings)

    def test_cols_map_takes_priority_over_bracket(self):
        from tableau_migrate.semantic.normalize import _resolve_field_owner

        cols_map = {"Stage Name": "Opportunities"}
        owner = _resolve_field_owner(
            field_name="[Account].[StageName]",
            field_label="Stage Name",
            cols_map=cols_map,
            table_names=["Opportunities", "Account"],
            primary_table="Opportunities",
            warnings=[],
        )
        assert owner == "Opportunities"


class TestCollectTableNames:
    """3.3 RED: _collect_table_names() — primary first, unique."""

    def test_extracts_unique_table_names(self):
        from tableau_migrate.semantic.normalize import _collect_table_names

        joins = _make_joins([
            ("Opportunities", "Account", "left"),
            ("Opportunities", "Owned By", "inner"),
        ])
        result = _collect_table_names(joins)
        assert "Opportunities" in result
        assert "Account" in result
        assert "Owned By" in result

    def test_primary_table_is_first(self):
        from tableau_migrate.semantic.normalize import _collect_table_names

        joins = _make_joins([
            ("Opportunities", "Account", "left"),
            ("Opportunities", "Owned By", "left"),
        ])
        result = _collect_table_names(joins)
        assert result[0] == "Opportunities"

    def test_no_duplicates(self):
        from tableau_migrate.semantic.normalize import _collect_table_names

        joins = _make_joins([
            ("Opportunities", "Account", "left"),
            ("Opportunities", "Account", "left"),
        ])
        result = _collect_table_names(joins)
        assert result.count("Account") == 1

    def test_empty_joins_returns_empty(self):
        from tableau_migrate.semantic.normalize import _collect_table_names

        result = _collect_table_names([])
        assert result == []


class TestTransformOnClause:
    """3.5 RED: _transform_on_clause() — [Table].[Field] → ${view.field}."""

    def test_transforms_tableau_ref(self):
        from tableau_migrate.semantic.normalize import _transform_on_clause

        table_to_view = {
            "Opportunities": "opportunities", "Account": "account"}
        result = _transform_on_clause(
            "[Opportunities].[AccountId] = [Account].[Id]",
            table_to_view,
        )
        assert result == "${opportunities.accountid} = ${account.id}"

    def test_no_op_on_plain_sql(self):
        from tableau_migrate.semantic.normalize import _transform_on_clause

        table_to_view = {"A": "a"}
        result = _transform_on_clause("a.id = b.id", table_to_view)
        assert result == "a.id = b.id"

    def test_transforms_multi_word_table_name(self):
        from tableau_migrate.semantic.normalize import _transform_on_clause

        table_to_view = {
            "Opportunities": "opportunities",
            "Owned By": "owned_by",
        }
        result = _transform_on_clause(
            "[Opportunities].[OwnerId] = [Owned By].[Id]",
            table_to_view,
        )
        assert result == "${opportunities.ownerid} = ${owned_by.id}"

    def test_unknown_table_left_as_is(self):
        from tableau_migrate.semantic.normalize import _transform_on_clause

        table_to_view = {"A": "a"}
        result = _transform_on_clause("[Unknown].[field]", table_to_view)
        assert result == "[Unknown].[field]"


class TestSplitByJoins:
    """3.7 RED: _split_by_joins() — two-table split, field assignment."""

    def _make_normalized_datasource(
        self,
        joins: list[JoinInventory],
        field_names: list[str],
        cols_map: dict[str, str] | None = None,
    ):
        from tableau_migrate.semantic.models import (
            NormalizedDatasource,
            NormalizedField,
        )
        fields = [
            NormalizedField(
                id=f"field_{n}",
                name=n,
                label=n,
            )
            for n in field_names
        ]
        return NormalizedDatasource(
            id="ds_test",
            name="opportunities",
            label="Opportunities",
            fields=fields,
        ), joins, cols_map or {}

    def test_two_table_split_produces_two_datasources(self):
        from tableau_migrate.semantic.normalize import _split_by_joins
        from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

        joins = _make_joins([("Opportunities", "Account", "left")])
        fields = [
            NormalizedField(id="f1", name="account_id", label="Account ID"),
            NormalizedField(id="f2", name="name", label="Name"),
        ]
        ds = NormalizedDatasource(
            id="ds_1", name="opportunities", label="Opportunities",
            fields=fields,
        )
        cols_map = {"Account ID": "Account"}

        result_ds, result_rels, warnings = _split_by_joins(
            ds, joins, cols_map, "workbook_123"
        )
        assert len(result_ds) == 2

    def test_fields_assigned_to_correct_table(self):
        from tableau_migrate.semantic.normalize import _split_by_joins
        from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

        joins = _make_joins([("Opportunities", "Account", "left")])
        fields = [
            NormalizedField(id="f1", name="account_id", label="Account ID"),
            NormalizedField(id="f2", name="name", label="Name"),
        ]
        ds = NormalizedDatasource(
            id="ds_1", name="opportunities", label="Opportunities",
            fields=fields,
        )
        cols_map = {"Account ID": "Account", "Name": "Opportunities"}

        result_ds, result_rels, warnings = _split_by_joins(
            ds, joins, cols_map, "workbook_123"
        )
        opp_ds = next(d for d in result_ds if d.name == "opportunities")
        acc_ds = next(d for d in result_ds if d.name == "account")
        assert any(f.name == "name" for f in opp_ds.fields)
        assert any(f.name == "account_id" for f in acc_ds.fields)

    def test_single_table_no_joins_returns_original(self):
        from tableau_migrate.semantic.normalize import _split_by_joins
        from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

        fields = [NormalizedField(id="f1", name="name", label="Name")]
        ds = NormalizedDatasource(
            id="ds_1", name="orders", label="Orders", fields=fields
        )
        result_ds, result_rels, warnings = _split_by_joins(
            ds, [], {}, "workbook_123"
        )
        assert len(result_ds) == 1
        assert result_ds[0].name == "orders"

    def test_split_produces_join_relationships(self):
        from tableau_migrate.semantic.normalize import _split_by_joins
        from tableau_migrate.semantic.models import NormalizedDatasource

        joins = _make_joins([("Opportunities", "Account", "left")])
        ds = NormalizedDatasource(
            id="ds_1", name="opportunities", label="Opportunities"
        )
        result_ds, result_rels, warnings = _split_by_joins(
            ds, joins, {}, "workbook_123"
        )
        assert len(result_rels) == 1
        assert result_rels[0].left_view == "opportunities"
        assert result_rels[0].right_view == "account"

    def test_split_datasource_has_source_table_set(self):
        from tableau_migrate.semantic.normalize import _split_by_joins
        from tableau_migrate.semantic.models import NormalizedDatasource

        joins = _make_joins([("Opportunities", "Account", "left")])
        ds = NormalizedDatasource(
            id="ds_1", name="opportunities", label="Opportunities"
        )
        result_ds, result_rels, warnings = _split_by_joins(
            ds, joins, {}, "workbook_123"
        )
        for d in result_ds:
            assert d.source_table is not None

    def test_bracket_qualified_field_gets_prefix_stripped(self):
        from tableau_migrate.semantic.normalize import _split_by_joins
        from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

        joins = _make_joins([("Opportunities", "Account", "left")])
        fields = [
            NormalizedField(
                id="f1",
                name="account_fax",
                label="Account Fax",
                original_tableau_name="[Account].[Fax]",
            ),
        ]
        ds = NormalizedDatasource(
            id="ds_1", name="opportunities", label="Opportunities",
            fields=fields,
        )
        cols_map = {"Account Fax": "Account"}
        result_ds, _, _ = _split_by_joins(ds, joins, cols_map, "workbook_123")
        acc_ds = next(d for d in result_ds if d.name == "account")
        assert len(acc_ds.fields) == 1


class TestNormalizeDataSourcesWithJoins:
    """3.9 RED: _normalize_datasources() calls _split_by_joins when joins non-empty."""

    def test_multi_table_produces_multiple_normalized_datasources(self):
        from tableau_migrate.inventory.models import (
            DatasourceInventory,
            WorkbookInventory,
        )
        from tableau_migrate.semantic.normalize import _normalize_datasources

        joins = _make_joins([("Opportunities", "Account", "left")])
        ds = DatasourceInventory(
            name="test_ds",
            caption="Test",
            joins=joins,
            cols_map={"Account ID": "Account"},
        )
        inventory = WorkbookInventory(
            workbook_name="test",
            datasources=[ds],
        )
        warnings: list[str] = []
        result_ds, result_rels = _normalize_datasources(
            inventory, "workbook_123", warnings
        )
        assert len(result_ds) >= 2

    def test_single_table_produces_one_datasource(self):
        from tableau_migrate.inventory.models import (
            DatasourceInventory,
            WorkbookInventory,
        )
        from tableau_migrate.semantic.normalize import _normalize_datasources

        ds = DatasourceInventory(name="orders", caption="Orders")
        inventory = WorkbookInventory(
            workbook_name="test",
            datasources=[ds],
        )
        warnings: list[str] = []
        result_ds, result_rels = _normalize_datasources(
            inventory, "workbook_123", warnings
        )
        assert len(result_ds) == 1
