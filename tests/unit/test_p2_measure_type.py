"""RED tests for P2: three-tier measure-type inference (tasks 3.1-3.5)."""
from __future__ import annotations


# ---------------------------------------------------------------------------
# 3.1-3.5 RED: _infer_measure_type three-tier logic
# ---------------------------------------------------------------------------

class TestInferMeasureTypeThreeTier:
    """Tasks 3.1-3.5: _infer_measure_type uses aggregation > name > datatype."""

    def test_aggregation_count_returns_count(self):
        """3.1: aggregation='Count' → 'count' regardless of datatype."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="integer", aggregation="Count"
        ) == "count"

    def test_aggregation_avg_returns_average(self):
        """3.2: aggregation='Avg' → 'average'."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="real", aggregation="Avg"
        ) == "average"

    def test_aggregation_sum_returns_sum(self):
        """Tier 1: aggregation='Sum' → 'sum'."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="real", aggregation="Sum"
        ) == "sum"

    def test_aggregation_min_returns_min(self):
        """Tier 1: aggregation='Min' → 'min'."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="real", aggregation="Min"
        ) == "min"

    def test_aggregation_max_returns_max(self):
        """Tier 1: aggregation='Max' → 'max'."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="real", aggregation="Max"
        ) == "max"

    def test_aggregation_countd_returns_count_distinct(self):
        """Tier 1: aggregation='CountD' → 'count_distinct'."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="string", aggregation="CountD"
        ) == "count_distinct"

    def test_name_heuristic_count_suffix(self):
        """3.3: name='order_count', no aggregation → 'count'."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="integer", aggregation=None, name="order_count"
        ) == "count"

    def test_name_heuristic_avg_prefix(self):
        """3.4: name='avg_discount', no aggregation → 'average'."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="real", aggregation=None, name="avg_discount"
        ) == "average"

    def test_name_heuristic_min_suffix(self):
        """Tier 2: name='price_min' → 'min'."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="real", aggregation=None, name="price_min"
        ) == "min"

    def test_name_heuristic_max_suffix(self):
        """Tier 2: name='score_max' → 'max'."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="real", aggregation=None, name="score_max"
        ) == "max"

    def test_datatype_fallback_integer(self):
        """3.5: no aggregation, no name pattern, integer → 'sum'."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="integer", aggregation=None, name="sales"
        ) == "sum"

    def test_datatype_fallback_real(self):
        """Tier 3: no aggregation, no name pattern, real → 'sum'."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="real", aggregation=None, name="revenue"
        ) == "sum"

    def test_datatype_fallback_string_unchanged(self):
        """Tier 3: string datatype with no pattern → 'count_distinct'."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="string", aggregation=None, name="category"
        ) == "count_distinct"

    def test_aggregation_overrides_name_heuristic(self):
        """Tier 1 beats tier 2: aggregation='Sum' on avg_something → 'sum'."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="real", aggregation="Sum", name="avg_something"
        ) == "sum"

    def test_name_overrides_datatype_fallback(self):
        """Tier 2 beats tier 3: name heuristic overrides datatype."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="integer", aggregation=None, name="total_count"
        ) == "count"

    def test_none_aggregation_none_name_defaults_to_sum(self):
        """Legacy path: no aggregation, no name → sum for integer."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(datatype="integer") == "sum"

    def test_case_insensitive_aggregation(self):
        """Aggregation matching is case-insensitive."""
        from tableau_migrate.agent.baseline import _infer_measure_type
        assert _infer_measure_type(
            datatype="integer", aggregation="count"
        ) == "count"
        assert _infer_measure_type(
            datatype="real", aggregation="AVG"
        ) == "average"
