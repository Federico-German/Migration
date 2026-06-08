"""RED tests for AdhocCluster field typing.

Bug: Tableau's built-in clustering feature creates fields named
AdhocCluster:N (e.g. AdhocCluster:1). These are cluster identifiers
(categorical labels: 1, 2, 3...) not quantities. The pipeline
currently preserves the integer datatype from the XML, producing
LookML `type: number` — which is wrong. Cluster IDs should be
`type: string`.

Fix: Detect AdhocCluster:* field name patterns during normalization
and override the datatype to string.
"""
from __future__ import annotations


class TestAdhocClusterTyping:
    """AdhocCluster fields should be typed as string, not integer."""

    def test_adhoccluster_field_normalized_as_string(self):
        """AdhocCluster:1 with datatype=integer should become
        datatype=string after normalization."""
        from tableau_migrate.inventory.models import (
            DatasourceInventory,
            FieldRef,
            WorkbookInventory,
        )
        from tableau_migrate.semantic.normalize import (
            normalize_inventory,
        )

        inv = WorkbookInventory(
            workbook_name="Test",
            datasources=[
                DatasourceInventory(
                    name="ds1",
                    caption="Test DS",
                    fields=[
                        FieldRef(
                            name="[AdhocCluster:1]",
                            datatype="integer",
                            role="dimension",
                        ),
                        FieldRef(
                            name="[Sales]",
                            datatype="real",
                            role="measure",
                        ),
                    ],
                ),
            ],
            worksheets=[],
        )

        normalized = normalize_inventory(inv)
        ds = normalized.datasources[0]
        cluster_field = next(
            f for f in ds.fields
            if "adhoccluster" in f.name
        )

        assert cluster_field.datatype == "string", (
            "AdhocCluster fields are categorical labels, "
            "not quantities — datatype should be string"
        )

    def test_adhoccluster_2_also_normalized_as_string(self):
        """AdhocCluster:2 should also be treated as string."""
        from tableau_migrate.inventory.models import (
            DatasourceInventory,
            FieldRef,
            WorkbookInventory,
        )
        from tableau_migrate.semantic.normalize import (
            normalize_inventory,
        )

        inv = WorkbookInventory(
            workbook_name="Test",
            datasources=[
                DatasourceInventory(
                    name="ds1",
                    caption="Test DS",
                    fields=[
                        FieldRef(
                            name="[AdhocCluster:2]",
                            datatype="integer",
                            role="dimension",
                        ),
                    ],
                ),
            ],
            worksheets=[],
        )

        normalized = normalize_inventory(inv)
        ds = normalized.datasources[0]
        cluster_field = ds.fields[0]

        assert cluster_field.datatype == "string"

    def test_non_cluster_integer_field_unchanged(self):
        """Regular integer fields should NOT have their datatype
        changed (regression guard)."""
        from tableau_migrate.inventory.models import (
            DatasourceInventory,
            FieldRef,
            WorkbookInventory,
        )
        from tableau_migrate.semantic.normalize import (
            normalize_inventory,
        )

        inv = WorkbookInventory(
            workbook_name="Test",
            datasources=[
                DatasourceInventory(
                    name="ds1",
                    caption="Test DS",
                    fields=[
                        FieldRef(
                            name="[Order ID]",
                            datatype="integer",
                            role="dimension",
                        ),
                    ],
                ),
            ],
            worksheets=[],
        )

        normalized = normalize_inventory(inv)
        ds = normalized.datasources[0]
        field = ds.fields[0]

        assert field.datatype == "integer", (
            "Regular integer fields must keep their datatype"
        )

    def test_adhoccluster_lookml_renders_as_string(self):
        """End-to-end: AdhocCluster in baseline should produce
        LookML type: string, not type: number."""
        from tableau_migrate.agent.baseline import (
            build_deterministic_baseline,
        )
        from tableau_migrate.semantic.models import (
            NormalizedDatasource,
            NormalizedField,
        )

        ds = NormalizedDatasource(
            id="ds_test",
            name="test_ds",
            label="Test DS",
            fields=[
                NormalizedField(
                    id="f_cluster",
                    name="adhoccluster_1",
                    label="AdhocCluster:1",
                    datatype="string",
                    role="dimension",
                ),
            ],
        )

        result = build_deterministic_baseline(ds)
        fields = result["views"][0]["fields"]
        cluster = fields[0]

        assert cluster["datatype"] == "string"
        assert cluster["lookml_type"] == "dimension"
