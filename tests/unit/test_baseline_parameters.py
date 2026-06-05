"""Tests for BUG-005: parameter-only datasources must not get sql_table_name.

Tasks 1.1–1.4, 1.6 — all must FAIL before implementation (RED phase).
"""
from pathlib import Path

import pytest

from tableau_migrate.agent.baseline import build_deterministic_baseline
from tableau_migrate.agent.schemas import ViewSchema
from tableau_migrate.semantic.models import NormalizedDatasource, NormalizedField

FIXTURE = Path(__file__).parent.parent / "fixtures" / "workbook_with_parameters.twb"


def _make_param_field(name: str, datatype: str = "integer") -> NormalizedField:
    return NormalizedField(
        id=f"field_{name}",
        name=name,
        label=name.replace("_", " ").title(),
        datatype=datatype,
        is_parameter=True,
        param_domain_type="range",
        param_default_value="500",
    )


def _make_regular_field(name: str, datatype: str = "string") -> NormalizedField:
    return NormalizedField(
        id=f"field_{name}",
        name=name,
        label=name.replace("_", " ").title(),
        datatype=datatype,
        role="dimension",
    )


def _make_param_only_ds() -> NormalizedDatasource:
    return NormalizedDatasource(
        id="datasource_abc123",
        name="parameters",
        label="Parameters",
        table_name=None,
        db_schema=None,
        fields=[
            _make_param_field("sales_threshold", "integer"),
            _make_param_field("select_region", "string"),
        ],
    )


# ---------------------------------------------------------------------------
# 1.1 — parameter-only datasource baseline must have sql_table_name=None
# ---------------------------------------------------------------------------

class TestParameterOnlyDatasourceBaseline:
    def test_parameter_only_datasource_has_no_sql_table_name(self):
        ds = _make_param_only_ds()
        result = build_deterministic_baseline(ds)
        view = result["views"][0]
        assert view["sql_table_name"] is None, (
            f"Expected sql_table_name=None for parameter-only datasource, "
            f"got: {view['sql_table_name']!r}"
        )

    # ---------------------------------------------------------------------------
    # 1.2 — mixed datasource (params + regular fields) must still get sql_table_name
    # ---------------------------------------------------------------------------

    def test_mixed_datasource_still_has_sql_table_name(self):
        ds = NormalizedDatasource(
            id="datasource_mixed",
            name="orders",
            label="Orders",
            table_name="orders",
            db_schema=None,
            fields=[
                _make_regular_field("order_id", "string"),
                _make_param_field("date_threshold", "date"),
            ],
        )
        result = build_deterministic_baseline(ds)
        view = result["views"][0]
        assert view["sql_table_name"] == "orders", (
            f"Mixed datasource must keep sql_table_name='orders', "
            f"got: {view['sql_table_name']!r}"
        )

    # ---------------------------------------------------------------------------
    # 1.3 — ViewSchema accepts sql_table_name=None
    # ---------------------------------------------------------------------------

    def test_view_schema_accepts_sql_table_name_none(self):
        schema = ViewSchema(
            name="parameters",
            source_datasource="Parameters",
            fields=[],
            sql_table_name=None,
        )
        assert schema.sql_table_name is None

    # ---------------------------------------------------------------------------
    # 1.4 — ViewSchema round-trips sql_table_name through model_dump
    # ---------------------------------------------------------------------------

    def test_view_schema_accepts_sql_table_name_value(self):
        schema = ViewSchema(
            name="orders",
            source_datasource="Orders",
            fields=[],
            sql_table_name="public.orders",
        )
        dumped = schema.model_dump()
        assert dumped["sql_table_name"] == "public.orders"

    # ---------------------------------------------------------------------------
    # 1.6 — end-to-end fixture test: Parameters datasource gets sql_table_name=None
    # ---------------------------------------------------------------------------

    def test_baseline_parameters_fixture_end_to_end(self):
        from tableau_migrate.inventory.extractor import extract_inventory
        from tableau_migrate.semantic.normalize import normalize_inventory
        from tableau_migrate.tableau_parser.parser import parse_file

        assert FIXTURE.exists(), f"Fixture not found: {FIXTURE}"

        doc = parse_file(FIXTURE)
        inventory = extract_inventory(doc)
        normalized = normalize_inventory(inventory)

        param_ds = next(
            (ds for ds in normalized.datasources if "parameter" in ds.name.lower()),
            None,
        )
        assert param_ds is not None, "Parameters datasource not found in normalized workbook"

        result = build_deterministic_baseline(param_ds)
        view = result["views"][0]
        assert view["sql_table_name"] is None, (
            f"End-to-end: expected sql_table_name=None for Parameters datasource, "
            f"got: {view['sql_table_name']!r}"
        )
