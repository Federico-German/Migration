"""Tests for LookML join-block generation (TDD RED phase)."""
from __future__ import annotations

import tempfile
from pathlib import Path


def _make_join_rel(left: str, right: str, sql_on: str = ""):
    from tableau_migrate.semantic.models import NormalizedJoinRelationship

    return NormalizedJoinRelationship(
        left_view=left,
        right_view=right,
        join_type="left",
        relationship="many_to_one",
        sql_on=sql_on or f"${{{left}.id}} = ${{{right}.{left}_id}}",
    )


def _make_normalized_layer(
    ds_names: list[str],
    join_rels: list,
):
    from tableau_migrate.semantic.models import (
        NormalizedDatasource,
        NormalizedSemanticLayer,
    )

    datasources = [
        NormalizedDatasource(
            id=f"ds_{n}", name=n, label=n.title()
        )
        for n in ds_names
    ]
    return NormalizedSemanticLayer(
        id="layer_test",
        name="test_workbook",
        label="Test Workbook",
        datasources=datasources,
        join_relationships=join_rels,
    )


class TestRenderModelWithJoins:
    """5.1 RED: render_model() with join_relationships produces join blocks."""

    def test_renders_join_block_for_relationship(self):
        from tableau_migrate.lookml.renderer import render_model

        rels = [_make_join_rel("opportunities", "account")]
        content = render_model(
            "test_model",
            ["opportunities", "account"],
            join_relationships=rels,
        )
        assert "join: account {" in content

    def test_join_block_has_relationship_field(self):
        from tableau_migrate.lookml.renderer import render_model

        rels = [_make_join_rel("opportunities", "account")]
        content = render_model(
            "test_model",
            ["opportunities", "account"],
            join_relationships=rels,
        )
        assert "relationship: many_to_one" in content

    def test_join_block_has_sql_on(self):
        from tableau_migrate.lookml.renderer import render_model

        rels = [_make_join_rel(
            "opportunities", "account",
            sql_on="${opportunities.account_id} = ${account.id}",
        )]
        content = render_model(
            "test_model",
            ["opportunities", "account"],
            join_relationships=rels,
        )
        assert "sql_on:" in content
        assert "${opportunities.account_id} = ${account.id}" in content

    def test_join_inside_correct_explore(self):
        from tableau_migrate.lookml.renderer import render_model

        rels = [_make_join_rel("opportunities", "account")]
        content = render_model(
            "test_model",
            ["opportunities", "account"],
            join_relationships=rels,
        )
        opp_explore_idx = content.index("explore: opportunities {")
        join_idx = content.index("join: account {")
        assert join_idx > opp_explore_idx

    def test_no_join_rels_renders_plain_explore(self):
        from tableau_migrate.lookml.renderer import render_model

        content = render_model(
            "test_model",
            ["orders"],
            join_relationships=[],
        )
        assert "explore: orders {" in content
        assert "join:" not in content

    def test_multiple_joins_all_rendered(self):
        from tableau_migrate.lookml.renderer import render_model

        rels = [
            _make_join_rel("opportunities", "account"),
            _make_join_rel("opportunities", "owned_by"),
        ]
        content = render_model(
            "test_model",
            ["opportunities", "account", "owned_by"],
            join_relationships=rels,
        )
        assert "join: account {" in content
        assert "join: owned_by {" in content


class TestWriteLookmlProjectMultipleViews:
    """5.3: render_view + render_model produce multiple view files for multi-table layer."""

    def test_writes_one_view_file_per_datasource(self):
        from tableau_migrate.lookml.renderer import render_view

        layer = _make_normalized_layer(
            ["opportunities", "account"],
            [_make_join_rel("opportunities", "account")],
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            views_dir = Path(tmpdir) / "lookml" / "views"
            views_dir.mkdir(parents=True, exist_ok=True)
            for ds in layer.datasources:
                artifact = render_view(ds)
                (views_dir /
                 f"{ds.name}.view.lkml").write_text(artifact.content)
            view_files = list(views_dir.glob("*.view.lkml"))
            assert len(view_files) == 2

    def test_view_file_names_match_datasource_names(self):
        from tableau_migrate.lookml.renderer import render_view

        layer = _make_normalized_layer(
            ["opportunities", "account"],
            [],
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            views_dir = Path(tmpdir) / "lookml" / "views"
            views_dir.mkdir(parents=True, exist_ok=True)
            for ds in layer.datasources:
                artifact = render_view(ds)
                (views_dir /
                 f"{ds.name}.view.lkml").write_text(artifact.content)
            names = {f.stem.replace(".view", "") for f in views_dir.iterdir()}
            assert "opportunities" in names
            assert "account" in names

    def test_model_file_includes_join_block(self):
        from tableau_migrate.lookml.renderer import render_model

        layer = _make_normalized_layer(
            ["opportunities", "account"],
            [_make_join_rel("opportunities", "account")],
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            models_dir = Path(tmpdir) / "lookml" / "models"
            models_dir.mkdir(parents=True, exist_ok=True)
            view_names = [ds.name for ds in layer.datasources]
            content = render_model(
                layer.name,
                view_names,
                join_relationships=list(layer.join_relationships),
            )
            (models_dir / "migrated.model.lkml").write_text(content)
            assert "join: account {" in content


class TestSplitDatasourceViewSqlTableName:
    """5.5 RED: split datasource views use per-table sql_table_name."""

    def test_split_view_uses_source_table(self):
        from tableau_migrate.lookml.renderer import render_view
        from tableau_migrate.semantic.models import NormalizedDatasource

        ds = NormalizedDatasource(
            id="ds_acc",
            name="account",
            label="Account",
            source_table="Account",
            table_name="Account",
        )
        artifact = render_view(ds)
        assert "Account" in artifact.content

    def test_single_table_view_no_source_table(self):
        from tableau_migrate.lookml.renderer import render_view
        from tableau_migrate.semantic.models import NormalizedDatasource

        ds = NormalizedDatasource(
            id="ds_orders",
            name="orders",
            label="Orders",
        )
        artifact = render_view(ds)
        assert "orders" in artifact.content.lower()
