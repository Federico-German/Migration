"""Tests for apply_overrides() — LookML patching (tasks 2.1-2.3)."""
from __future__ import annotations

from pathlib import Path

import pytest

from tableau_migrate.review.schemas import FieldOverrideEntry
from tableau_migrate.review.overrides import apply_overrides, save_override


def _make_view_file(lookml_dir: Path, view_name: str, content: str) -> Path:
    lookml_dir.mkdir(parents=True, exist_ok=True)
    p = lookml_dir / f"{view_name}.view.lkml"
    p.write_text(content)
    return p


SIMPLE_VIEW = """\
view: order_facts {
  measure: total_sales {
    type: sum
    sql: ${TABLE}.sales ;;
  }

  measure: profit_ratio {
    type: number
    sql: ${profit} / NULLIF(${sales}, 0) ;;
  }

  dimension: order_id {
    type: number
    sql: ${TABLE}.order_id ;;
  }
}
"""

OVERRIDE_LOOKML = "measure: profit_ratio {\n  type: number\n  sql: SAFE_DIVIDE(${profit}, ${sales}) ;;\n}"


@pytest.mark.unit
class TestApplyOverrides:
    def test_no_overrides_file_returns_empty_list(self, tmp_path):
        result = apply_overrides(tmp_path)
        assert result == []

    def test_empty_overrides_returns_empty_list(self, tmp_path):
        (tmp_path / "field_overrides.json").write_text("[]")
        result = apply_overrides(tmp_path)
        assert result == []

    def test_override_replaces_field_block(self, tmp_path):
        lookml_dir = tmp_path / "lookml" / "views"
        _make_view_file(lookml_dir, "order_facts", SIMPLE_VIEW)

        entry = FieldOverrideEntry(
            field="order_facts.profit_ratio",
            view="order_facts",
            lookml=OVERRIDE_LOOKML,
        )
        save_override(tmp_path, entry)

        patched = apply_overrides(tmp_path)
        assert len(patched) == 1

        content = (lookml_dir / "order_facts.view.lkml").read_text()
        assert "SAFE_DIVIDE" in content

    def test_non_overridden_fields_are_unchanged(self, tmp_path):
        lookml_dir = tmp_path / "lookml" / "views"
        _make_view_file(lookml_dir, "order_facts", SIMPLE_VIEW)

        entry = FieldOverrideEntry(
            field="order_facts.profit_ratio",
            view="order_facts",
            lookml=OVERRIDE_LOOKML,
        )
        save_override(tmp_path, entry)
        apply_overrides(tmp_path)

        content = (lookml_dir / "order_facts.view.lkml").read_text()
        assert "total_sales" in content
        assert "order_id" in content

    def test_returns_relative_path_of_patched_file(self, tmp_path):
        lookml_dir = tmp_path / "lookml" / "views"
        _make_view_file(lookml_dir, "order_facts", SIMPLE_VIEW)

        entry = FieldOverrideEntry(
            field="order_facts.profit_ratio",
            view="order_facts",
            lookml=OVERRIDE_LOOKML,
        )
        save_override(tmp_path, entry)
        patched = apply_overrides(tmp_path)
        assert patched[0] == "lookml/views/order_facts.view.lkml"

    def test_missing_view_file_skips_gracefully(self, tmp_path):
        entry = FieldOverrideEntry(
            field="nonexistent_view.some_field",
            view="nonexistent_view",
            lookml="measure: some_field { type: count }",
        )
        save_override(tmp_path, entry)
        result = apply_overrides(tmp_path)
        assert result == []


@pytest.mark.unit
class TestApplyOverridesEdgeCases:
    def test_field_block_at_start_of_file(self, tmp_path):
        content = "view: v {\n  dimension: first_field {\n    type: string\n    sql: ${TABLE}.x ;;\n  }\n\n  dimension: other {\n    type: number\n    sql: 1 ;;\n  }\n}\n"
        lookml_dir = tmp_path / "lookml" / "views"
        _make_view_file(lookml_dir, "v", content)

        override = "dimension: first_field {\n  type: string\n  sql: ${TABLE}.y ;;\n}"
        entry = FieldOverrideEntry(field="v.first_field", view="v", lookml=override)
        save_override(tmp_path, entry)
        apply_overrides(tmp_path)

        result = (lookml_dir / "v.view.lkml").read_text()
        assert "${TABLE}.y" in result
        assert "other" in result

    def test_field_with_nested_braces_in_sql(self, tmp_path):
        content = "view: v {\n  measure: complex {\n    type: number\n    sql: CASE WHEN ${x} > 0 THEN ${y} ELSE ${z} END ;;\n  }\n}\n"
        lookml_dir = tmp_path / "lookml" / "views"
        _make_view_file(lookml_dir, "v", content)

        override = "measure: complex {\n  type: number\n  sql: ${simple} ;;\n}"
        entry = FieldOverrideEntry(field="v.complex", view="v", lookml=override)
        save_override(tmp_path, entry)
        apply_overrides(tmp_path)

        result = (lookml_dir / "v.view.lkml").read_text()
        assert "${simple}" in result

    def test_multiple_fields_overridden_in_same_file(self, tmp_path):
        content = "view: v {\n  dimension: a {\n    type: string\n    sql: old_a ;;\n  }\n\n  dimension: b {\n    type: string\n    sql: old_b ;;\n  }\n}\n"
        lookml_dir = tmp_path / "lookml" / "views"
        _make_view_file(lookml_dir, "v", content)

        e1 = FieldOverrideEntry(field="v.a", view="v", lookml="dimension: a {\n  type: string\n  sql: new_a ;;\n}")
        e2 = FieldOverrideEntry(field="v.b", view="v", lookml="dimension: b {\n  type: string\n  sql: new_b ;;\n}")
        save_override(tmp_path, e1)
        save_override(tmp_path, e2)
        patched = apply_overrides(tmp_path)

        result = (lookml_dir / "v.view.lkml").read_text()
        assert "new_a" in result
        assert "new_b" in result
        assert len(patched) == 1
