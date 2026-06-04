"""RED tests for P2: primary key detection (tasks 4.1-4.5)."""
from __future__ import annotations


def _make_field(name, lookml_type="dimension", datatype="integer"):
    return {
        "name": name,
        "lookml_type": lookml_type,
        "datatype": datatype,
        "primary_key": False,
    }


# ---------------------------------------------------------------------------
# 4.1-4.5 RED: _detect_primary_key heuristic
# ---------------------------------------------------------------------------

class TestDetectPrimaryKey:
    """Tasks 4.1-4.5: _detect_primary_key selects the best PK candidate."""

    def test_exact_id_field_is_pk(self):
        """4.1: field named 'id' (dimension, integer) → PK."""
        from tableau_migrate.agent.baseline import _detect_primary_key
        fields = [
            _make_field("id", "dimension", "integer"),
            _make_field("name", "dimension", "string"),
        ]
        assert _detect_primary_key(fields) == "id"

    def test_order_id_field_is_pk_when_no_id(self):
        """4.2: 'order_id' (dimension, integer) → PK when no exact 'id'."""
        from tableau_migrate.agent.baseline import _detect_primary_key
        fields = [
            _make_field("order_id", "dimension", "integer"),
            _make_field("name", "dimension", "string"),
        ]
        assert _detect_primary_key(fields) == "order_id"

    def test_measure_order_id_not_pk(self):
        """4.3: 'order_id' as measure → NOT selected as PK."""
        from tableau_migrate.agent.baseline import _detect_primary_key
        fields = [
            _make_field("order_id", "measure", "integer"),
            _make_field("name", "dimension", "string"),
        ]
        assert _detect_primary_key(fields) is None

    def test_no_id_fields_returns_none(self):
        """4.4: no *_id fields → no PK."""
        from tableau_migrate.agent.baseline import _detect_primary_key
        fields = [
            _make_field("name", "dimension", "string"),
            _make_field("amount", "measure", "real"),
        ]
        assert _detect_primary_key(fields) is None

    def test_shortest_id_wins_on_tie(self):
        """4.5: multiple *_id fields → shortest name wins."""
        from tableau_migrate.agent.baseline import _detect_primary_key
        fields = [
            _make_field("customer_order_id", "dimension", "integer"),
            _make_field("order_id", "dimension", "integer"),
            _make_field("line_item_id", "dimension", "integer"),
        ]
        assert _detect_primary_key(fields) == "order_id"

    def test_exact_id_beats_order_id(self):
        """Score 3 (exact 'id') beats score 2 ('*_id')."""
        from tableau_migrate.agent.baseline import _detect_primary_key
        fields = [
            _make_field("order_id", "dimension", "integer"),
            _make_field("id", "dimension", "integer"),
        ]
        assert _detect_primary_key(fields) == "id"

    def test_string_id_also_selected(self):
        """'id' with datatype string is also a valid PK candidate."""
        from tableau_migrate.agent.baseline import _detect_primary_key
        fields = [
            _make_field("id", "dimension", "string"),
        ]
        assert _detect_primary_key(fields) == "id"

    def test_non_id_dimension_not_selected(self):
        """Dimension not matching any PK pattern → not selected."""
        from tableau_migrate.agent.baseline import _detect_primary_key
        fields = [
            _make_field("region", "dimension", "string"),
            _make_field("amount", "measure", "real"),
        ]
        assert _detect_primary_key(fields) is None


class TestPrimaryKeyWiredIntoBaseline:
    """Task 4.7: primary_key set in build_deterministic_baseline output."""

    def _ds_with_fields(self, fields):
        from tableau_migrate.inventory.models import WorkbookInventory
        from tableau_migrate.semantic.normalize import normalize_inventory
        raw_ds = {
            "name": "TestDS",
            "caption": "Test DS",
            "connection_class": "postgres",
            "fields": fields,
            "calculated_fields": [],
        }
        wb = WorkbookInventory.model_validate({
            "workbook_name": "test",
            "datasources": [raw_ds],
        })
        normalized = normalize_inventory(wb)
        return normalized.datasources[0]

    def test_id_field_gets_primary_key_true(self):
        """4.1 wired: 'id' dimension gets primary_key=True."""
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        ds = self._ds_with_fields([
            {"name": "[id]", "datatype": "integer", "role": "dimension"},
            {"name": "[Name]", "datatype": "string", "role": "dimension"},
        ])
        result = build_deterministic_baseline(ds)
        fields = result["views"][0]["fields"]
        id_field = next(f for f in fields if f["name"] == "id")
        name_field = next(f for f in fields if f["name"] == "name")
        assert id_field["primary_key"] is True
        assert name_field["primary_key"] is False

    def test_order_id_gets_primary_key_true_when_no_id(self):
        """4.2 wired: 'order_id' gets primary_key=True when no 'id'."""
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        ds = self._ds_with_fields([
            {"name": "[Order ID]", "datatype": "integer", "role": "dimension"},
            {"name": "[Name]", "datatype": "string", "role": "dimension"},
        ])
        result = build_deterministic_baseline(ds)
        fields = result["views"][0]["fields"]
        order_id = next(f for f in fields if f["name"] == "order_id")
        assert order_id["primary_key"] is True

    def test_no_pk_when_no_id_fields(self):
        """4.4 wired: no *_id fields → all primary_key=False."""
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        ds = self._ds_with_fields([
            {"name": "[City]", "datatype": "string", "role": "dimension"},
            {"name": "[Sales]", "datatype": "real", "role": "measure"},
        ])
        result = build_deterministic_baseline(ds)
        fields = result["views"][0]["fields"]
        assert all(f["primary_key"] is False for f in fields)

    def test_measure_order_id_not_pk(self):
        """4.3 wired: order_id as measure → primary_key=False."""
        from tableau_migrate.agent.baseline import build_deterministic_baseline
        ds = self._ds_with_fields([
            {"name": "[Order ID]", "datatype": "integer", "role": "measure"},
        ])
        result = build_deterministic_baseline(ds)
        fields = result["views"][0]["fields"]
        assert all(f["primary_key"] is False for f in fields)
