"""Tests for FieldDescription and DescriptionBatch Pydantic schemas (Task 1.1)."""
import pytest
from pydantic import ValidationError


class TestFieldDescription:
    """FieldDescription has name and description as required string fields."""

    def test_field_description_basic(self):
        from tableau_migrate.agent.schemas import FieldDescription
        fd = FieldDescription(name="order_id", description="Unique order identifier")
        assert fd.name == "order_id"
        assert fd.description == "Unique order identifier"

    def test_field_description_name_required(self):
        from tableau_migrate.agent.schemas import FieldDescription
        with pytest.raises(ValidationError):
            FieldDescription(description="some description")  # type: ignore[call-arg]

    def test_field_description_description_required(self):
        from tableau_migrate.agent.schemas import FieldDescription
        with pytest.raises(ValidationError):
            FieldDescription(name="order_id")  # type: ignore[call-arg]

    def test_field_description_name_is_str(self):
        from tableau_migrate.agent.schemas import FieldDescription
        fd = FieldDescription(name="sales_amount", description="Total sales in USD")
        assert isinstance(fd.name, str)

    def test_field_description_description_is_str(self):
        from tableau_migrate.agent.schemas import FieldDescription
        fd = FieldDescription(name="sales_amount", description="Total sales in USD")
        assert isinstance(fd.description, str)

    def test_field_description_serialization(self):
        from tableau_migrate.agent.schemas import FieldDescription
        fd = FieldDescription(name="profit_ratio", description="Ratio of profit to sales")
        dumped = fd.model_dump()
        assert dumped == {"name": "profit_ratio", "description": "Ratio of profit to sales"}


class TestDescriptionBatch:
    """DescriptionBatch contains a list of FieldDescription items."""

    def test_description_batch_basic(self):
        from tableau_migrate.agent.schemas import DescriptionBatch, FieldDescription
        batch = DescriptionBatch(
            descriptions=[
                FieldDescription(name="order_id", description="Unique order identifier"),
                FieldDescription(name="sales", description="Total sales amount"),
            ]
        )
        assert len(batch.descriptions) == 2

    def test_description_batch_empty_list(self):
        from tableau_migrate.agent.schemas import DescriptionBatch
        batch = DescriptionBatch(descriptions=[])
        assert batch.descriptions == []

    def test_description_batch_descriptions_required(self):
        from tableau_migrate.agent.schemas import DescriptionBatch
        with pytest.raises(ValidationError):
            DescriptionBatch()  # type: ignore[call-arg]

    def test_description_batch_items_are_field_description(self):
        from tableau_migrate.agent.schemas import DescriptionBatch, FieldDescription
        batch = DescriptionBatch(
            descriptions=[FieldDescription(name="x", description="the x field")]
        )
        assert isinstance(batch.descriptions[0], FieldDescription)

    def test_description_batch_serialization(self):
        from tableau_migrate.agent.schemas import DescriptionBatch, FieldDescription
        batch = DescriptionBatch(
            descriptions=[FieldDescription(name="order_id", description="Order ID")]
        )
        dumped = batch.model_dump()
        assert "descriptions" in dumped
        assert dumped["descriptions"][0] == {"name": "order_id", "description": "Order ID"}

    def test_description_batch_rejects_non_list(self):
        from tableau_migrate.agent.schemas import DescriptionBatch
        with pytest.raises(ValidationError):
            DescriptionBatch(descriptions="not a list")  # type: ignore[arg-type]
