"""Tests for cross-datasource parameter edges in semantic/graph.py (task 7.1)."""
import logging

import pytest

from tableau_migrate.semantic.graph import build_graph
from tableau_migrate.semantic.models import (
    NormalizedDatasource,
    NormalizedField,
    NormalizedWorkbook,
)


def _make_workbook(datasources, worksheets=None, dashboards=None):
    return NormalizedWorkbook(
        id="wb_test",
        name="test",
        label="Test",
        datasources=datasources,
        worksheets=worksheets or [],
        dashboards=dashboards or [],
    )


def _make_ds(id_, name, fields):
    return NormalizedDatasource(
        id=id_, name=name, label=name, fields=fields
    )


def _make_field(id_, name, label, formula=None, referenced_fields=None):
    return NormalizedField(
        id=id_,
        name=name,
        label=label,
        formula=formula,
        referenced_fields=referenced_fields or [],
    )


def _make_param_field(id_, name, label, original_tableau_name=None):
    return NormalizedField(
        id=id_,
        name=name,
        label=label,
        is_parameter=True,
        param_domain_type="range",
        original_tableau_name=original_tableau_name,
    )


class TestGraphParameterEdges:
    def test_same_datasource_field_ref_resolves_as_before(self):
        sales = _make_field("f_sales", "sales", "Sales")
        calc = _make_field(
            "f_calc", "above_below", "Above Below",
            formula="IF [Sales] >= 100 THEN 1 ELSE 0 END",
            referenced_fields=["[Sales]"],
        )
        ds = _make_ds("ds1", "salesdata", [sales, calc])
        wb = _make_workbook([ds])
        graph = build_graph(wb)
        edge_types = {(e.source, e.target): e.type for e in graph.edges}
        assert ("f_calc", "f_sales") in edge_types
        assert edge_types[("f_calc", "f_sales")
                          ] == "calculated_field_depends_on_field"

    def test_cross_datasource_parameter_ref_resolves(self):
        param = _make_param_field("p1", "sales_threshold", "Sales Threshold")
        param_ds = _make_ds("ds_params", "parameters", [param])

        calc = _make_field(
            "f_calc", "above_below", "Above Below",
            formula='IF [Sales] >= [Parameter 1] THEN "A" ELSE "B" END',
            referenced_fields=["[Sales Threshold]"],
        )
        sales = _make_field("f_sales", "sales", "Sales")
        data_ds = _make_ds("ds_data", "salesdata", [sales, calc])

        wb = _make_workbook([param_ds, data_ds])
        graph = build_graph(wb)
        edge_types = {(e.source, e.target): e.type for e in graph.edges}
        assert ("f_calc", "p1") in edge_types

    def test_cross_datasource_parameter_edge_type(self):
        param = _make_param_field("p1", "sales_threshold", "Sales Threshold")
        param_ds = _make_ds("ds_params", "parameters", [param])

        calc = _make_field(
            "f_calc", "above_below", "Above Below",
            formula="formula",
            referenced_fields=["[Sales Threshold]"],
        )
        data_ds = _make_ds("ds_data", "salesdata", [calc])

        wb = _make_workbook([param_ds, data_ds])
        graph = build_graph(wb)
        edge_types = {(e.source, e.target): e.type for e in graph.edges}
        assert edge_types.get(("f_calc", "p1")) == \
            "calculated_field_depends_on_parameter"

    def test_missing_refs_silently_skipped(self):
        calc = _make_field(
            "f_calc", "calc", "Calc",
            formula="formula",
            referenced_fields=["[NonExistent]"],
        )
        ds = _make_ds("ds1", "ds", [calc])
        wb = _make_workbook([ds])
        graph = build_graph(wb)
        calc_edges = [e for e in graph.edges if e.source == "f_calc"]
        assert calc_edges == []

    def test_internal_name_ref_with_original_tableau_name(self):
        param = _make_param_field(
            "p1", "sales_threshold", "Sales Threshold",
            original_tableau_name="[Parameter 1]",
        )
        param_ds = _make_ds("ds_params", "parameters", [param])

        sales = _make_field("f_sales", "sales", "Sales")
        calc = _make_field(
            "f_calc", "above_sales_threshold", "Above Sales Threshold",
            formula="IF [Sales] >= [Parameter 1] THEN 1 ELSE 0 END",
            referenced_fields=["[Sales]", "[Parameter 1]"],
        )
        data_ds = _make_ds("ds_data", "salesdata", [sales, calc])

        wb = _make_workbook([param_ds, data_ds])
        graph = build_graph(wb)
        edge_types = {(e.source, e.target): e.type for e in graph.edges}
        assert ("f_calc", "f_sales") in edge_types, "sales edge missing"
        assert ("f_calc", "p1") in edge_types, "parameter edge missing"
        assert edge_types[("f_calc", "p1")
                          ] == "calculated_field_depends_on_parameter"

    def test_internal_name_ref_without_original_tableau_name_warns(self, caplog):
        param = _make_param_field(
            "p1", "sales_threshold", "Sales Threshold",
            original_tableau_name=None,
        )
        param_ds = _make_ds("ds_params", "parameters", [param])

        sales = _make_field("f_sales", "sales", "Sales")
        calc = _make_field(
            "f_calc", "above_sales_threshold", "Above Sales Threshold",
            formula="IF [Sales] >= [Parameter 1] THEN 1 ELSE 0 END",
            referenced_fields=["[Sales]", "[Parameter 1]"],
        )
        data_ds = _make_ds("ds_data", "salesdata", [sales, calc])

        wb = _make_workbook([param_ds, data_ds])
        with caplog.at_level(logging.WARNING, logger="tableau_migrate.semantic.graph"):
            graph = build_graph(wb)
        edge_types = {(e.source, e.target): e.type for e in graph.edges}
        assert ("f_calc", "f_sales") in edge_types, "sales edge must still be emitted"
        assert ("f_calc", "p1") not in edge_types, \
            "parameter edge cannot be resolved without original_tableau_name"
        assert any(
            "original_tableau_name=None" in r.message
            for r in caplog.records
        ), "expected warning about unresolvable parameter ref"

    def test_same_datasource_lookup_not_broken_by_global_index(self):
        field_a = _make_field("f_a", "revenue", "Revenue")
        field_b = _make_field(
            "f_b", "calc", "Calc",
            formula="formula",
            referenced_fields=["[Revenue]"],
        )
        ds = _make_ds("ds1", "ds", [field_a, field_b])
        wb = _make_workbook([ds])
        graph = build_graph(wb)
        edge_types = {(e.source, e.target): e.type for e in graph.edges}
        assert ("f_b", "f_a") in edge_types
        assert edge_types[("f_b", "f_a")
                          ] == "calculated_field_depends_on_field"
