"""Tests for _extract_joins() and _extract_cols_map() (TDD RED phase)."""
from __future__ import annotations

import xml.etree.ElementTree as ET


def _make_flat_join_xml(
    left_name: str,
    left_table: str,
    right_name: str,
    right_table: str,
    join_type: str = "left",
    left_op: str = "",
    right_op: str = "",
) -> ET.Element:
    """Build a flat join relation element with two table children."""
    join_el = ET.Element("relation", {"type": "join", "join": join_type})
    clause = ET.SubElement(join_el, "clause", {"type": "join"})
    expr = ET.SubElement(clause, "expression", {"op": "="})
    ET.SubElement(expr, "expression", {"op": left_op})
    ET.SubElement(expr, "expression", {"op": right_op})
    ET.SubElement(
        join_el, "relation",
        {"type": "table", "name": left_name, "table": f"[{left_table}]"},
    )
    ET.SubElement(
        join_el, "relation",
        {"type": "table", "name": right_name, "table": f"[{right_table}]"},
    )
    return join_el


def _make_nested_join_xml() -> ET.Element:
    """Build a nested join: outer(inner(TableA, TableB), TableC)."""
    inner = ET.Element("relation", {"type": "join", "join": "inner"})
    inner_clause = ET.SubElement(inner, "clause", {"type": "join"})
    inner_expr = ET.SubElement(inner_clause, "expression", {"op": "="})
    ET.SubElement(inner_expr, "expression", {"op": "[A].[id]"})
    ET.SubElement(inner_expr, "expression", {"op": "[B].[a_id]"})
    ET.SubElement(
        inner, "relation",
        {"type": "table", "name": "A", "table": "[A]"},
    )
    ET.SubElement(
        inner, "relation",
        {"type": "table", "name": "B", "table": "[B]"},
    )

    outer = ET.Element("relation", {"type": "join", "join": "left"})
    outer_clause = ET.SubElement(outer, "clause", {"type": "join"})
    outer_expr = ET.SubElement(outer_clause, "expression", {"op": "="})
    ET.SubElement(outer_expr, "expression", {"op": "[A].[id]"})
    ET.SubElement(outer_expr, "expression", {"op": "[C].[a_id]"})
    outer.insert(0, inner)
    ET.SubElement(
        outer, "relation",
        {"type": "table", "name": "C", "table": "[C]"},
    )
    return outer


class TestExtractJoins:
    """2.1 RED: _extract_joins() unit tests."""

    def test_flat_join_produces_one_entry(self):
        from tableau_migrate.inventory.extractor import _extract_joins

        rel = _make_flat_join_xml(
            "Opportunity", "Opportunity",
            "Account", "Account",
            join_type="left",
            left_op="[Opportunity].[AccountId]",
            right_op="[Account].[Id]",
        )
        result = _extract_joins(rel)
        assert len(result) == 1
        j = result[0]
        assert j.left_table == "Opportunity"
        assert j.right_table == "Account"
        assert j.join_type == "left"
        assert "[Opportunity].[AccountId]" in j.on_clause
        assert "[Account].[Id]" in j.on_clause

    def test_flat_join_preserves_table_names(self):
        from tableau_migrate.inventory.extractor import _extract_joins

        rel = _make_flat_join_xml(
            "Opportunities", "Opportunity",
            "Owned By", "User",
            join_type="inner",
            left_op="[Opportunities].[OwnerId]",
            right_op="[Owned By].[Id]",
        )
        result = _extract_joins(rel)
        assert len(result) == 1
        assert result[0].left_table == "Opportunities"
        assert result[0].right_table == "Owned By"

    def test_nested_join_produces_two_entries(self):
        from tableau_migrate.inventory.extractor import _extract_joins

        rel = _make_nested_join_xml()
        result = _extract_joins(rel)
        assert len(result) == 2

    def test_nested_join_left_table_is_deepest_leaf(self):
        from tableau_migrate.inventory.extractor import _extract_joins

        rel = _make_nested_join_xml()
        result = _extract_joins(rel)
        # outer join: deepest left-most leaf of inner is A
        outer_entry = next(r for r in result if r.right_table == "C")
        assert outer_entry.left_table == "A"

    def test_nested_join_inner_entry_correct(self):
        from tableau_migrate.inventory.extractor import _extract_joins

        rel = _make_nested_join_xml()
        result = _extract_joins(rel)
        inner_entry = next(r for r in result if r.right_table == "B")
        assert inner_entry.left_table == "A"
        assert inner_entry.join_type == "inner"

    def test_no_join_element_returns_empty_list(self):
        from tableau_migrate.inventory.extractor import _extract_joins

        table_rel = ET.Element(
            "relation", {"type": "table",
                         "name": "Orders", "table": "[Orders]"}
        )
        result = _extract_joins(table_rel)
        assert result == []

    def test_join_type_defaults_to_inner_when_absent(self):
        from tableau_migrate.inventory.extractor import _extract_joins

        join_el = ET.Element("relation", {"type": "join"})
        clause = ET.SubElement(join_el, "clause", {"type": "join"})
        expr = ET.SubElement(clause, "expression", {"op": "="})
        ET.SubElement(expr, "expression", {"op": "[A].[id]"})
        ET.SubElement(expr, "expression", {"op": "[B].[a_id]"})
        ET.SubElement(join_el, "relation", {"type": "table", "name": "A"})
        ET.SubElement(join_el, "relation", {"type": "table", "name": "B"})
        result = _extract_joins(join_el)
        assert len(result) == 1
        assert result[0].join_type == "inner"

    def test_on_clause_extracted_from_expression_ops(self):
        from tableau_migrate.inventory.extractor import _extract_joins

        rel = _make_flat_join_xml(
            "Opportunities", "Opportunity",
            "Account", "Account",
            join_type="left",
            left_op="[Opportunities].[AccountId]",
            right_op="[Account].[Id]",
        )
        result = _extract_joins(rel)
        assert result[0].on_clause == (
            "[Opportunities].[AccountId] = [Account].[Id]"
        )


class TestExtractColsMap:
    """2.3 RED: _extract_cols_map() unit tests."""

    def test_cols_map_entry_stripped_brackets(self):
        from tableau_migrate.inventory.extractor import _extract_cols_map

        ds_el = ET.Element("datasource")
        cols_el = ET.SubElement(ds_el, "cols")
        ET.SubElement(
            cols_el, "map",
            {"key": "[Account Fax]", "value": "[Account].[Fax]"},
        )
        result = _extract_cols_map(ds_el)
        assert result == {"Account Fax": "Account"}

    def test_cols_map_multiple_entries(self):
        from tableau_migrate.inventory.extractor import _extract_cols_map

        ds_el = ET.Element("datasource")
        cols_el = ET.SubElement(ds_el, "cols")
        ET.SubElement(
            cols_el, "map",
            {"key": "[Account Fax]", "value": "[Account].[Fax]"},
        )
        ET.SubElement(
            cols_el, "map",
            {"key": "[About Me]", "value": "[Owned By].[AboutMe]"},
        )
        result = _extract_cols_map(ds_el)
        assert result["Account Fax"] == "Account"
        assert result["About Me"] == "Owned By"

    def test_no_cols_element_returns_empty_dict(self):
        from tableau_migrate.inventory.extractor import _extract_cols_map

        ds_el = ET.Element("datasource")
        result = _extract_cols_map(ds_el)
        assert result == {}

    def test_cols_map_strips_brackets_from_key(self):
        from tableau_migrate.inventory.extractor import _extract_cols_map

        ds_el = ET.Element("datasource")
        cols_el = ET.SubElement(ds_el, "cols")
        ET.SubElement(
            cols_el, "map",
            {"key": "[Stage Name]", "value": "[Opportunities].[StageName]"},
        )
        result = _extract_cols_map(ds_el)
        assert "Stage Name" in result
        assert "[Stage Name]" not in result


class TestExtractDatasourcesWiring:
    """2.5 RED: _extract_datasources() populates joins and cols_map."""

    def test_extract_datasources_populates_joins(self):
        from tableau_migrate.inventory.extractor import _extract_datasources

        join_rel = _make_flat_join_xml(
            "Opportunity", "Opportunity",
            "Account", "Account",
            join_type="left",
            left_op="[Opportunity].[AccountId]",
            right_op="[Account].[Id]",
        )
        ds_el = ET.Element("datasource", {"name": "test_ds"})
        conn_el = ET.SubElement(ds_el, "connection", {"class": "sqlserver"})
        conn_el.append(join_rel)
        container = ET.Element("datasources")
        container.append(ds_el)
        wrapper = ET.Element("workbook")
        wrapper.append(container)

        warnings: list = []
        result = _extract_datasources(wrapper, warnings)
        assert len(result) == 1
        assert len(result[0].joins) == 1
        assert result[0].joins[0].left_table == "Opportunity"
        assert result[0].joins[0].right_table == "Account"

    def test_extract_datasources_populates_cols_map(self):
        from tableau_migrate.inventory.extractor import _extract_datasources

        ds_el = ET.Element("datasource", {"name": "test_ds"})
        ET.SubElement(ds_el, "connection", {"class": "sqlserver"})
        cols_el = ET.SubElement(ds_el, "cols")
        ET.SubElement(
            cols_el, "map",
            {"key": "[Account Fax]", "value": "[Account].[Fax]"},
        )
        container = ET.Element("datasources")
        container.append(ds_el)
        wrapper = ET.Element("workbook")
        wrapper.append(container)

        warnings: list = []
        result = _extract_datasources(wrapper, warnings)
        assert result[0].cols_map == {"Account Fax": "Account"}

    def test_extract_datasources_no_joins_is_empty(self):
        from tableau_migrate.inventory.extractor import _extract_datasources

        ds_el = ET.Element("datasource", {"name": "plain_ds"})
        conn_el = ET.SubElement(ds_el, "connection", {"class": "excel"})
        ET.SubElement(
            conn_el, "relation",
            {"type": "table", "name": "Sheet1", "table": "[Sheet1]"},
        )
        container = ET.Element("datasources")
        container.append(ds_el)
        wrapper = ET.Element("workbook")
        wrapper.append(container)

        warnings: list = []
        result = _extract_datasources(wrapper, warnings)
        assert result[0].joins == []
        assert result[0].cols_map == {}
