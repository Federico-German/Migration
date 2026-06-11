"""Tests for SQL table name extraction (fix-sql-table-name-extraction change).

Tasks: 1.1, 1.3, 2.2, 3.1, 4.1, 5.1, 6.1
"""
from __future__ import annotations

import pytest


# ---------------------------------------------------------------------------
# 1.1  DatasourceInventory has db_schema and table_name Optional fields
# ---------------------------------------------------------------------------

class TestDatasourceInventoryTableFields:
    """Task 1.1: db_schema and table_name Optional fields on DatasourceInventory."""

    def test_db_schema_defaults_to_none(self):
        from tableau_migrate.inventory.models import DatasourceInventory
        ds = DatasourceInventory(name="orders")
        assert ds.db_schema is None

    def test_table_name_defaults_to_none(self):
        from tableau_migrate.inventory.models import DatasourceInventory
        ds = DatasourceInventory(name="orders")
        assert ds.table_name is None

    def test_db_schema_and_table_name_round_trip(self):
        from tableau_migrate.inventory.models import DatasourceInventory
        ds = DatasourceInventory(
            name="orders", db_schema="PUBLIC", table_name="ORDERS")
        data = ds.model_dump()
        assert data["db_schema"] == "PUBLIC"
        assert data["table_name"] == "ORDERS"
        restored = DatasourceInventory.model_validate(data)
        assert restored.db_schema == "PUBLIC"
        assert restored.table_name == "ORDERS"

    def test_none_values_round_trip(self):
        from tableau_migrate.inventory.models import DatasourceInventory
        ds = DatasourceInventory(name="csv_source")
        data = ds.model_dump()
        restored = DatasourceInventory.model_validate(data)
        assert restored.db_schema is None
        assert restored.table_name is None

    def test_custom_sql_field_defaults_to_none(self):
        from tableau_migrate.inventory.models import DatasourceInventory
        ds = DatasourceInventory(name="orders")
        assert ds.custom_sql is None

    def test_custom_sql_field_stored_when_provided(self):
        from tableau_migrate.inventory.models import DatasourceInventory
        ds = DatasourceInventory(name="custom_ds", custom_sql="SELECT 1")
        assert ds.custom_sql == "SELECT 1"


# ---------------------------------------------------------------------------
# 1.3  NormalizedDatasource has db_schema and table_name Optional fields
# ---------------------------------------------------------------------------

class TestNormalizedDatasourceTableFields:
    """Task 1.3: db_schema and table_name Optional fields on NormalizedDatasource."""

    def test_db_schema_defaults_to_none(self):
        from tableau_migrate.semantic.models import NormalizedDatasource
        ds = NormalizedDatasource(id="ds_1", name="orders", label="Orders")
        assert ds.db_schema is None

    def test_table_name_defaults_to_none(self):
        from tableau_migrate.semantic.models import NormalizedDatasource
        ds = NormalizedDatasource(id="ds_1", name="orders", label="Orders")
        assert ds.table_name is None

    def test_db_schema_and_table_name_round_trip(self):
        from tableau_migrate.semantic.models import NormalizedDatasource
        ds = NormalizedDatasource(
            id="ds_1", name="orders", label="Orders",
            db_schema="PUBLIC", table_name="ORDERS",
        )
        data = ds.model_dump()
        assert data["db_schema"] == "PUBLIC"
        assert data["table_name"] == "ORDERS"
        restored = NormalizedDatasource.model_validate(data)
        assert restored.db_schema == "PUBLIC"
        assert restored.table_name == "ORDERS"

    def test_none_values_round_trip(self):
        from tableau_migrate.semantic.models import NormalizedDatasource
        ds = NormalizedDatasource(id="ds_1", name="csv_source", label="CSV")
        data = ds.model_dump()
        restored = NormalizedDatasource.model_validate(data)
        assert restored.db_schema is None
        assert restored.table_name is None

    def test_custom_sql_field_defaults_to_none(self):
        from tableau_migrate.semantic.models import NormalizedDatasource
        ds = NormalizedDatasource(id="ds_1", name="orders", label="Orders")
        assert ds.custom_sql is None

    def test_custom_sql_field_stored_when_provided(self):
        from tableau_migrate.semantic.models import NormalizedDatasource
        ds = NormalizedDatasource(
            id="ds_1", name="custom_ds", label="Custom DS",
            custom_sql="SELECT 1",
        )
        assert ds.custom_sql == "SELECT 1"


# ---------------------------------------------------------------------------
# 2.2  Relation extraction scenarios (requires fixture workbook_with_relation.twb)
# ---------------------------------------------------------------------------

class TestRelationExtraction:
    """Task 2.2: db_schema+table from <relation>, fallback, custom SQL, multiple."""

    def test_db_schema_and_table_extracted(self, workbook_with_relation_path):
        from tableau_migrate.ingestion.loader import load_workbook
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = load_workbook(workbook_with_relation_path)
        inv = extract_inventory(doc)

        ds = next(d for d in inv.datasources if d.name == "orders_db")
        assert ds.db_schema == "PUBLIC"
        assert ds.table_name == "ORDERS"

    def test_table_only_no_db_schema(self, workbook_with_relation_path):
        from tableau_migrate.ingestion.loader import load_workbook
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = load_workbook(workbook_with_relation_path)
        inv = extract_inventory(doc)

        ds = next(d for d in inv.datasources if d.name ==
                  "orders_no_schema")
        assert ds.db_schema is None
        assert ds.table_name == "ORDERS"

    def test_no_relation_yields_none_fields(self, workbook_with_relation_path):
        from tableau_migrate.ingestion.loader import load_workbook
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = load_workbook(workbook_with_relation_path)
        inv = extract_inventory(doc)

        ds = next(d for d in inv.datasources if d.name == "csv_source")
        assert ds.db_schema is None
        assert ds.table_name is None

    def test_custom_sql_relation_yields_none_and_warning(self, workbook_with_relation_path):
        from tableau_migrate.ingestion.loader import load_workbook
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = load_workbook(workbook_with_relation_path)
        inv = extract_inventory(doc)

        ds = next(d for d in inv.datasources if d.name == "custom_sql_ds")
        assert ds.db_schema is None
        assert ds.table_name is None
        assert any("custom SQL" in w for w in inv.warnings)

    def test_multiple_relations_uses_first_table_type(self, workbook_with_relation_path):
        from tableau_migrate.ingestion.loader import load_workbook
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = load_workbook(workbook_with_relation_path)
        inv = extract_inventory(doc)

        ds = next(d for d in inv.datasources if d.name == "multi_relation_ds")
        assert ds.db_schema == "SALES"
        assert ds.table_name == "CUSTOMERS"

    def test_custom_sql_text_is_extracted(self, workbook_with_relation_path):
        from tableau_migrate.ingestion.loader import load_workbook
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = load_workbook(workbook_with_relation_path)
        inv = extract_inventory(doc)

        ds = next(d for d in inv.datasources if d.name == "custom_sql_ds")
        assert ds.custom_sql == "SELECT * FROM orders WHERE active = 1"

    def test_table_based_datasource_has_no_custom_sql(
        self, workbook_with_relation_path
    ):
        from tableau_migrate.ingestion.loader import load_workbook
        from tableau_migrate.inventory.extractor import extract_inventory

        doc = load_workbook(workbook_with_relation_path)
        inv = extract_inventory(doc)

        ds = next(d for d in inv.datasources if d.name == "orders_db")
        assert ds.custom_sql is None


# ---------------------------------------------------------------------------
# 3.1  _normalize_datasources propagates db_schema and table_name
# ---------------------------------------------------------------------------

class TestNormalizeDatasourcesPropagation:
    """Task 3.1: db_schema and table_name pass through normalization unchanged."""

    def test_db_schema_and_table_name_pass_through(self):
        from tableau_migrate.inventory.models import (
            DatasourceInventory, WorkbookInventory,
        )
        from tableau_migrate.semantic.normalize import normalize_inventory

        ds = DatasourceInventory(
            name="orders", caption="Orders",
            db_schema="PUBLIC", table_name="ORDERS",
        )
        inv = WorkbookInventory(datasources=[ds])
        normalized = normalize_inventory(inv)

        nds = normalized.datasources[0]
        assert nds.db_schema == "PUBLIC"
        assert nds.table_name == "ORDERS"

    def test_none_values_pass_through(self):
        from tableau_migrate.inventory.models import (
            DatasourceInventory, WorkbookInventory,
        )
        from tableau_migrate.semantic.normalize import normalize_inventory

        ds = DatasourceInventory(name="csv_source", caption="CSV")
        inv = WorkbookInventory(datasources=[ds])
        normalized = normalize_inventory(inv)

        nds = normalized.datasources[0]
        assert nds.db_schema is None
        assert nds.table_name is None

    def test_custom_sql_passes_through_normalization(self):
        from tableau_migrate.inventory.models import (
            DatasourceInventory, WorkbookInventory,
        )
        from tableau_migrate.semantic.normalize import normalize_inventory

        ds = DatasourceInventory(
            name="custom_ds", caption="Custom DS",
            custom_sql="SELECT id FROM users",
        )
        inv = WorkbookInventory(datasources=[ds])
        normalized = normalize_inventory(inv)

        nds = normalized.datasources[0]
        assert nds.custom_sql == "SELECT id FROM users"

    def test_null_custom_sql_passes_through_normalization(self):
        from tableau_migrate.inventory.models import (
            DatasourceInventory, WorkbookInventory,
        )
        from tableau_migrate.semantic.normalize import normalize_inventory

        ds = DatasourceInventory(
            name="orders", caption="Orders",
            table_name="ORDERS",
        )
        inv = WorkbookInventory(datasources=[ds])
        normalized = normalize_inventory(inv)

        nds = normalized.datasources[0]
        assert nds.custom_sql is None


# ---------------------------------------------------------------------------
# 4.1  render_view builds correct sql_table_name from db_schema/table_name
# ---------------------------------------------------------------------------

class TestRenderViewSqlTableName:
    """Task 4.1: sql_table_name from db_schema+table, table only, fallback to name."""

    def test_db_schema_and_table_produce_qualified_name(self):
        from tableau_migrate.semantic.models import NormalizedDatasource
        from tableau_migrate.lookml.renderer import render_view

        ds = NormalizedDatasource(
            id="ds_1", name="orders", label="Orders",
            db_schema="PUBLIC", table_name="ORDERS",
        )
        artifact = render_view(ds)
        assert "sql_table_name: PUBLIC.ORDERS ;;" in artifact.content

    def test_table_only_produces_unqualified_name(self):
        from tableau_migrate.semantic.models import NormalizedDatasource
        from tableau_migrate.lookml.renderer import render_view

        ds = NormalizedDatasource(
            id="ds_1", name="orders", label="Orders",
            db_schema=None, table_name="ORDERS",
        )
        artifact = render_view(ds)
        assert "sql_table_name: ORDERS ;;" in artifact.content

    def test_no_table_metadata_falls_back_to_ds_name(self):
        from tableau_migrate.semantic.models import NormalizedDatasource
        from tableau_migrate.lookml.renderer import render_view

        ds = NormalizedDatasource(
            id="ds_1", name="superstore", label="Superstore",
            db_schema=None, table_name=None,
        )
        artifact = render_view(ds)
        assert "sql_table_name: superstore ;;" in artifact.content


# ---------------------------------------------------------------------------
# 5.1  build_deterministic_baseline includes sql_table_name in view dict
# ---------------------------------------------------------------------------

def _make_normalized_ds(raw_dict):
    """Normalize a raw datasource dict to NormalizedDatasource."""
    from tableau_migrate.inventory.models import WorkbookInventory
    from tableau_migrate.semantic.normalize import normalize_inventory
    wb = WorkbookInventory.model_validate({
        "workbook_name": "test",
        "datasources": [raw_dict],
    })
    return normalize_inventory(wb).datasources[0]


class TestBaselineSqlTableName:
    """Task 5.1: build_deterministic_baseline includes sql_table_name in view."""

    def test_sql_table_name_included_when_db_schema_and_table_present(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = _make_normalized_ds({
            "name": "orders",
            "caption": "Orders",
            "connection_class": "snowflake",
            "dbname": "ANALYTICS",
            "server": "acme.snowflake",
            "db_schema": "PUBLIC",
            "table_name": "ORDERS",
            "fields": [],
            "calculated_fields": [],
        })
        result = build_deterministic_baseline(ds)
        view = result["views"][0]
        assert "sql_table_name" in view
        assert view["sql_table_name"] == "PUBLIC.ORDERS"

    def test_sql_table_name_table_only_when_no_db_schema(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = _make_normalized_ds({
            "name": "orders",
            "caption": "Orders",
            "db_schema": None,
            "table_name": "ORDERS",
            "fields": [],
            "calculated_fields": [],
        })
        result = build_deterministic_baseline(ds)
        view = result["views"][0]
        assert view["sql_table_name"] == "ORDERS"

    def test_sql_table_name_falls_back_to_name_when_no_metadata(self):
        from tableau_migrate.agent.baseline import build_deterministic_baseline

        ds = _make_normalized_ds({
            "name": "superstore",
            "caption": "Sample Superstore",
            "db_schema": None,
            "table_name": None,
            "fields": [],
            "calculated_fields": [],
        })
        result = build_deterministic_baseline(ds)
        view = result["views"][0]
        assert "sql_table_name" in view
        assert view["sql_table_name"] == "sample_superstore"


# ---------------------------------------------------------------------------
# 6.1  Integration: render_view produces correct sql_table_name
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_write_lookml_project_uses_extracted_sql_table_name(tmp_path):
    """6.1 render_view uses db_schema/table metadata for sql_table_name."""
    from tableau_migrate.inventory.models import (
        DatasourceInventory, WorkbookInventory,
    )
    from tableau_migrate.semantic.normalize import normalize_inventory
    from tableau_migrate.lookml.renderer import render_view

    ds = DatasourceInventory(
        name="orders", caption="Orders",
        connection_class="snowflake",
        db_schema="PUBLIC", table_name="ORDERS",
    )
    inv = WorkbookInventory(workbook_name="TestWorkbook", datasources=[ds])
    normalized = normalize_inventory(inv)

    views_dir = tmp_path / "lookml" / "views"
    views_dir.mkdir(parents=True, exist_ok=True)
    for normalized_ds in normalized.datasources:
        artifact = render_view(normalized_ds)
        (views_dir /
         f"{normalized_ds.name}.view.lkml").write_text(artifact.content)

    view_files = list(views_dir.glob("*.view.lkml"))
    assert len(view_files) >= 1

    content = view_files[0].read_text()
    assert "sql_table_name: PUBLIC.ORDERS ;;" in content
