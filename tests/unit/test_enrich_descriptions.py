"""Tests for _enrich_descriptions() helper (Tasks 3.1–4.2)."""
import logging
from unittest.mock import MagicMock


def _make_field_dict(**overrides):
    base = {
        "name": "order_id",
        "original_name": "[Order ID]",
        "lookml_type": "dimension",
        "datatype": "string",
        "sql": "${TABLE}.order_id",
        "label": "Order ID",
        "description": None,
        "migration_risk": "low",
        "confidence": 0.95,
        "reasoning": "plain column",
        "needs_human_review": False,
        "formula": None,
        "primary_key": True,
        "hidden": False,
        "value_format_name": None,
        "timeframes": None,
        "measure_type": None,
    }
    base.update(overrides)
    return base


def _make_description_batch(pairs):
    from tableau_migrate.agent.schemas import DescriptionBatch, FieldDescription
    return DescriptionBatch(
        descriptions=[
            FieldDescription(name=n, description=d) for n, d in pairs
        ]
    )


class TestEnrichDescriptionsMerge:
    """3.1 — descriptions merged, None preserved for skipped, no overwrite."""

    def test_descriptions_merged_into_fields(self):
        from tableau_migrate.agent.descriptions import _enrich_descriptions
        fields = [
            _make_field_dict(name="order_id", description=None),
            _make_field_dict(name="sales", description=None),
        ]
        batch_result = _make_description_batch([
            ("order_id", "Unique order identifier"),
            ("sales", "Total sales amount"),
        ])
        mock_structured = MagicMock()
        mock_structured.batch.return_value = [batch_result]
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured

        result = _enrich_descriptions(mock_llm, fields, "Orders DS")
        assert result["order_id"] == "Unique order identifier"
        assert result["sales"] == "Total sales amount"

    def test_none_description_remains_for_skipped_field(self):
        from tableau_migrate.agent.descriptions import _enrich_descriptions
        fields = [
            _make_field_dict(name="order_id", description=None),
            _make_field_dict(name="skipped_field", description=None),
        ]
        batch_result = _make_description_batch([
            ("order_id", "Unique order identifier"),
        ])
        mock_structured = MagicMock()
        mock_structured.batch.return_value = [batch_result]
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured

        result = _enrich_descriptions(mock_llm, fields, "Orders DS")
        assert result.get("order_id") == "Unique order identifier"
        assert "skipped_field" not in result

    def test_already_described_fields_not_overwritten(self):
        from tableau_migrate.agent.descriptions import _enrich_descriptions
        fields = [
            _make_field_dict(
                name="order_id",
                description="Already a good description",
            ),
            _make_field_dict(name="sales", description=None),
        ]
        batch_result = _make_description_batch([
            ("sales", "Total sales amount"),
        ])
        mock_structured = MagicMock()
        mock_structured.batch.return_value = [batch_result]
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured

        result = _enrich_descriptions(mock_llm, fields, "Orders DS")
        assert "order_id" not in result
        assert result["sales"] == "Total sales amount"

    def test_empty_undescribed_list_skips_llm_call(self):
        from tableau_migrate.agent.descriptions import _enrich_descriptions
        fields = [
            _make_field_dict(name="order_id", description="Already described"),
        ]
        mock_structured = MagicMock()
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured

        result = _enrich_descriptions(mock_llm, fields, "Orders DS")
        assert result == {}
        mock_structured.batch.assert_not_called()


class TestEnrichDescriptionsSlimPayload:
    """3.2 — only slim field attributes sent to LLM."""

    SLIM_KEYS = {"name", "original_name",
                 "lookml_type", "datatype", "sql", "formula"}
    EXCLUDED_KEYS = {
        "confidence", "hidden", "timeframes", "measure_type",
        "primary_key", "value_format_name", "needs_human_review",
        "migration_risk",
    }

    def test_only_slim_keys_in_llm_input(self):
        from tableau_migrate.agent.descriptions import _enrich_descriptions
        fields = [_make_field_dict(name="order_id", description=None)]

        captured_inputs = []

        def capture_batch(inputs, config=None):
            captured_inputs.extend(inputs)
            return [_make_description_batch([("order_id", "desc")])]

        mock_structured = MagicMock()
        mock_structured.batch.side_effect = capture_batch
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured

        _enrich_descriptions(mock_llm, fields, "DS")

        assert len(captured_inputs) > 0
        user_msg_content = captured_inputs[0]
        for excluded in self.EXCLUDED_KEYS:
            assert excluded not in str(user_msg_content), (
                f"Excluded key '{excluded}' found in LLM input"
            )

    def test_excluded_attributes_not_in_payload(self):
        from tableau_migrate.agent.descriptions import _enrich_descriptions
        fields = [
            _make_field_dict(
                name="tricky",
                description=None,
                confidence=0.1,
                hidden=True,
                primary_key=True,
            )
        ]
        captured_inputs = []

        def capture_batch(inputs, config=None):
            captured_inputs.extend(inputs)
            return [_make_description_batch([("tricky", "The tricky field")])]

        mock_structured = MagicMock()
        mock_structured.batch.side_effect = capture_batch
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured

        _enrich_descriptions(mock_llm, fields, "DS")
        assert len(captured_inputs) > 0
        content_str = str(captured_inputs[0])
        assert "confidence" not in content_str
        assert "hidden" not in content_str


class TestEnrichDescriptionsBatching:
    """3.3 — fields split into batch_size chunks, batch() called with max_concurrency."""

    def test_fields_split_into_chunks_of_batch_size(self):
        from tableau_migrate.agent.descriptions import _enrich_descriptions
        fields = [
            _make_field_dict(name=f"field_{i}", description=None)
            for i in range(10)
        ]
        captured_batch_calls = []

        def capture_batch(inputs, config=None):
            captured_batch_calls.append(inputs)
            return [
                _make_description_batch(
                    [(f"field_{i}", f"desc {i}") for i in range(len(fields))]
                )
            ]

        mock_structured = MagicMock()
        mock_structured.batch.side_effect = capture_batch
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured

        _enrich_descriptions(mock_llm, fields, "DS", batch_size=3)

        all_inputs = [inp for call in captured_batch_calls for inp in call]
        assert len(all_inputs) == 4

    def test_batch_called_with_max_concurrency_config(self):
        from tableau_migrate.agent.descriptions import _enrich_descriptions
        fields = [
            _make_field_dict(name=f"field_{i}", description=None)
            for i in range(5)
        ]
        batch_results = [
            _make_description_batch(
                [(f"field_{i}", f"desc {i}") for i in range(5)]
            )
        ]
        mock_structured = MagicMock()
        mock_structured.batch.return_value = batch_results
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured

        _enrich_descriptions(mock_llm, fields, "DS", max_concurrency=3)

        call_kwargs = mock_structured.batch.call_args
        config_arg = call_kwargs[1].get("config") or (
            call_kwargs[0][1] if len(call_kwargs[0]) > 1 else None
        )
        assert config_arg is not None
        assert config_arg.get("max_concurrency") == 3

    def test_datasource_name_in_user_message(self):
        from tableau_migrate.agent.descriptions import _enrich_descriptions
        fields = [_make_field_dict(name="order_id", description=None)]
        captured_inputs = []

        def capture_batch(inputs, config=None):
            captured_inputs.extend(inputs)
            return [_make_description_batch([("order_id", "Order identifier")])]

        mock_structured = MagicMock()
        mock_structured.batch.side_effect = capture_batch
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured

        _enrich_descriptions(mock_llm, fields, "Salesforce Pipeline DS")

        assert len(captured_inputs) > 0
        assert "Salesforce Pipeline DS" in str(captured_inputs[0])


class TestEnrichDescriptionsTrulyParallel:
    """Parallel batching — batch() must be called ONCE with all chunk messages.

    The implementation must collect all per-chunk messages and dispatch them
    in a single structured_llm.batch(all_messages) call so that
    max_concurrency actually parallelises across chunks.

    These tests are RED against the old serial-loop implementation and GREEN
    only after the single-batch-call refactor.
    """

    def test_batch_called_once_for_multiple_chunks(self):
        """batch() must be invoked exactly once regardless of chunk count."""
        from tableau_migrate.agent.descriptions import _enrich_descriptions

        fields = [
            _make_field_dict(name=f"field_{i}", description=None)
            for i in range(10)
        ]

        def fake_batch(inputs, config=None):
            return [
                _make_description_batch([(f"field_{i}", f"desc {i}")])
                for i in range(len(inputs))
            ]

        mock_structured = MagicMock()
        mock_structured.batch.side_effect = fake_batch
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured

        _enrich_descriptions(mock_llm, fields, "DS", batch_size=3)

        assert mock_structured.batch.call_count == 1, (
            f"batch() should be called once with all chunks, "
            f"but was called {mock_structured.batch.call_count} times"
        )

    def test_single_batch_call_receives_all_chunk_messages(self):
        """The single batch() call must receive one message-list per chunk."""
        from tableau_migrate.agent.descriptions import _enrich_descriptions

        fields = [
            _make_field_dict(name=f"field_{i}", description=None)
            for i in range(9)
        ]

        captured_inputs = []

        def fake_batch(inputs, config=None):
            captured_inputs.extend(inputs)
            return [
                _make_description_batch([(f"field_{i}", f"desc {i}")])
                for i in range(len(inputs))
            ]

        mock_structured = MagicMock()
        mock_structured.batch.side_effect = fake_batch
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured

        _enrich_descriptions(mock_llm, fields, "DS", batch_size=3)

        assert len(captured_inputs) == 3, (
            f"Expected 3 chunk messages in the single batch() call "
            f"(9 fields / batch_size=3), got {len(captured_inputs)}"
        )


class TestEnrichDescriptionsErrorHandling:
    """4.1–4.2 — graceful degradation on batch failures."""

    def test_failed_batch_fields_remain_undescribed(self):
        from tableau_migrate.agent.descriptions import _enrich_descriptions
        fields = [
            _make_field_dict(name="field_a", description=None),
            _make_field_dict(name="field_b", description=None),
            _make_field_dict(name="field_c", description=None),
        ]

        bad_result = MagicMock()
        bad_result.descriptions = property(lambda self: (_ for _ in ()).throw(
            RuntimeError("malformed result")
        ))
        good_result = _make_description_batch([("field_c", "Field C desc")])

        mock_structured = MagicMock()
        mock_structured.batch.return_value = [bad_result, good_result]
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured

        result = _enrich_descriptions(
            mock_llm, fields, "DS", batch_size=2
        )
        assert "field_a" not in result
        assert "field_b" not in result
        assert result.get("field_c") == "Field C desc"

    def test_successful_batches_still_merge_after_partial_failure(self):
        from tableau_migrate.agent.descriptions import _enrich_descriptions
        fields = [
            _make_field_dict(name="good_field", description=None),
            _make_field_dict(name="bad_field_batch", description=None),
        ]

        good_result = _make_description_batch(
            [("good_field", "The good field")]
        )
        bad_result = MagicMock()
        bad_result.descriptions = property(lambda self: (_ for _ in ()).throw(
            RuntimeError("malformed result")
        ))

        mock_structured = MagicMock()
        mock_structured.batch.return_value = [good_result, bad_result]
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured

        result = _enrich_descriptions(
            mock_llm, fields, "DS", batch_size=1
        )
        assert result.get("good_field") == "The good field"

    def test_total_failure_returns_empty_dict(self):
        from tableau_migrate.agent.descriptions import _enrich_descriptions
        fields = [_make_field_dict(name="order_id", description=None)]
        mock_structured = MagicMock()
        mock_structured.batch.side_effect = RuntimeError(
            "catastrophic failure")
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured

        result = _enrich_descriptions(mock_llm, fields, "DS")
        assert result == {}

    def test_total_failure_logs_error(self, caplog):
        from tableau_migrate.agent.descriptions import _enrich_descriptions
        fields = [_make_field_dict(name="order_id", description=None)]
        mock_structured = MagicMock()
        mock_structured.batch.side_effect = RuntimeError(
            "catastrophic failure")
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured

        with caplog.at_level(logging.ERROR):
            _enrich_descriptions(mock_llm, fields, "DS")

        assert any(
            "error" in r.message.lower() or "fail" in r.message.lower()
            or "catastrophic" in r.message.lower()
            for r in caplog.records
        )
