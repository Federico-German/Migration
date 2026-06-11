"""Tests for FieldOverrideEntry schema and override persistence (tasks 1.1-1.6)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest


# ---------------------------------------------------------------------------
# Task 1.1 — FieldOverrideEntry schema
# ---------------------------------------------------------------------------

@pytest.mark.unit
class TestFieldOverrideEntrySchema:
    def test_valid_entry_is_created(self):
        from tableau_migrate.review.schemas import FieldOverrideEntry

        entry = FieldOverrideEntry(
            field="order_facts.profit_ratio",
            view="order_facts",
            lookml="measure: profit_ratio { type: number }",
        )
        assert entry.field == "order_facts.profit_ratio"
        assert entry.view == "order_facts"
        assert entry.lookml == "measure: profit_ratio { type: number }"

    def test_accepted_at_is_set_automatically(self):
        from tableau_migrate.review.schemas import FieldOverrideEntry

        entry = FieldOverrideEntry(
            field="order_facts.profit_ratio",
            view="order_facts",
            lookml="measure: profit_ratio { type: number }",
        )
        assert isinstance(entry.accepted_at, datetime)

    def test_accepted_at_can_be_provided(self):
        from tableau_migrate.review.schemas import FieldOverrideEntry

        ts = datetime(2026, 1, 1, tzinfo=timezone.utc)
        entry = FieldOverrideEntry(
            field="order_facts.profit_ratio",
            view="order_facts",
            lookml="measure: profit_ratio { type: number }",
            accepted_at=ts,
        )
        assert entry.accepted_at == ts

    def test_missing_field_raises(self):
        from pydantic import ValidationError
        from tableau_migrate.review.schemas import FieldOverrideEntry

        with pytest.raises(ValidationError):
            FieldOverrideEntry(view="order_facts", lookml="x")  # type: ignore[call-arg]

    def test_missing_lookml_raises(self):
        from pydantic import ValidationError
        from tableau_migrate.review.schemas import FieldOverrideEntry

        with pytest.raises(ValidationError):
            FieldOverrideEntry(field="order_facts.profit_ratio", view="order_facts")  # type: ignore[call-arg]


# ---------------------------------------------------------------------------
# Tasks 1.3 + 1.5 — save_override and load_overrides
# ---------------------------------------------------------------------------

@pytest.mark.unit
class TestSaveOverride:
    def test_first_save_creates_file(self, tmp_path):
        from tableau_migrate.review.schemas import FieldOverrideEntry
        from tableau_migrate.review.overrides import save_override

        entry = FieldOverrideEntry(
            field="order_facts.profit_ratio",
            view="order_facts",
            lookml="measure: profit_ratio { type: number }",
        )
        save_override(tmp_path, entry)

        override_file = tmp_path / "field_overrides.json"
        assert override_file.exists()
        data = json.loads(override_file.read_text())
        assert len(data) == 1
        assert data[0]["field"] == "order_facts.profit_ratio"

    def test_different_field_appends(self, tmp_path):
        from tableau_migrate.review.schemas import FieldOverrideEntry
        from tableau_migrate.review.overrides import save_override

        e1 = FieldOverrideEntry(field="v.a", view="v", lookml="dimension: a {}")
        e2 = FieldOverrideEntry(field="v.b", view="v", lookml="dimension: b {}")
        save_override(tmp_path, e1)
        save_override(tmp_path, e2)

        data = json.loads((tmp_path / "field_overrides.json").read_text())
        assert len(data) == 2

    def test_same_field_replaces_existing(self, tmp_path):
        from tableau_migrate.review.schemas import FieldOverrideEntry
        from tableau_migrate.review.overrides import save_override

        e1 = FieldOverrideEntry(field="v.x", view="v", lookml="old lookml")
        e2 = FieldOverrideEntry(field="v.x", view="v", lookml="new lookml")
        save_override(tmp_path, e1)
        save_override(tmp_path, e2)

        data = json.loads((tmp_path / "field_overrides.json").read_text())
        assert len(data) == 1
        assert data[0]["lookml"] == "new lookml"

    def test_saved_entry_contains_required_keys(self, tmp_path):
        from tableau_migrate.review.schemas import FieldOverrideEntry
        from tableau_migrate.review.overrides import save_override

        entry = FieldOverrideEntry(field="v.x", view="v", lookml="x")
        save_override(tmp_path, entry)

        data = json.loads((tmp_path / "field_overrides.json").read_text())
        record = data[0]
        assert "field" in record
        assert "view" in record
        assert "lookml" in record
        assert "accepted_at" in record


@pytest.mark.unit
class TestLoadOverrides:
    def test_missing_file_returns_empty_list(self, tmp_path):
        from tableau_migrate.review.overrides import load_overrides

        result = load_overrides(tmp_path)
        assert result == []

    def test_valid_file_returns_entries(self, tmp_path):
        from tableau_migrate.review.schemas import FieldOverrideEntry
        from tableau_migrate.review.overrides import save_override, load_overrides

        e1 = FieldOverrideEntry(field="v.a", view="v", lookml="dimension: a {}")
        e2 = FieldOverrideEntry(field="v.b", view="v", lookml="dimension: b {}")
        save_override(tmp_path, e1)
        save_override(tmp_path, e2)

        entries = load_overrides(tmp_path)
        assert len(entries) == 2
        assert all(isinstance(e, FieldOverrideEntry) for e in entries)

    def test_empty_json_array_returns_empty_list(self, tmp_path):
        from tableau_migrate.review.overrides import load_overrides

        (tmp_path / "field_overrides.json").write_text("[]")
        result = load_overrides(tmp_path)
        assert result == []
