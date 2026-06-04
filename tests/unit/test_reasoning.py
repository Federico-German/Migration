"""Tests for reasoning records module (Task 8)."""
import json

from tableau_migrate.agent.reasoning import (
    create_reasoning_record,
    serialize_reasoning_log,
)


class TestReasoningRecordStructure:
    """Verify all required fields exist and have correct types."""

    def test_all_required_fields_present(self):
        record = create_reasoning_record(
            phase="analyze",
            decision="Classified [Sales] as sum measure",
            reasoning_chain=[
                "Formula uses SUM aggregation",
                "No row-level operations present",
            ],
            alternatives_considered=[
                "Could be average — rejected, formula is SUM",
            ],
            confidence=0.95,
        )
        assert "id" in record
        assert "phase" in record
        assert "decision" in record
        assert "reasoning_chain" in record
        assert "alternatives_considered" in record
        assert "confidence" in record
        assert "token_usage" in record
        assert "timestamp" in record

    def test_reasoning_chain_is_ordered_list(self):
        chain = ["Step 1: check formula",
                 "Step 2: check type", "Step 3: decide"]
        record = create_reasoning_record(
            phase="analyze",
            decision="Test decision",
            reasoning_chain=chain,
            alternatives_considered=[],
            confidence=0.9,
        )
        assert isinstance(record["reasoning_chain"], list)
        assert record["reasoning_chain"] == chain

    def test_alternatives_documented(self):
        alts = ["Option A — rejected because X",
                "Option B — rejected because Y"]
        record = create_reasoning_record(
            phase="generate",
            decision="Used dimension_group",
            reasoning_chain=["Date field → dimension_group"],
            alternatives_considered=alts,
            confidence=0.8,
        )
        assert isinstance(record["alternatives_considered"], list)
        assert record["alternatives_considered"] == alts

    def test_confidence_is_float_between_0_and_1(self):
        record = create_reasoning_record(
            phase="analyze",
            decision="d",
            reasoning_chain=[],
            alternatives_considered=[],
            confidence=0.75,
        )
        assert isinstance(record["confidence"], float)
        assert 0.0 <= record["confidence"] <= 1.0

    def test_phase_stored_correctly(self):
        for phase in ["ingest", "analyze", "generate", "validate"]:
            record = create_reasoning_record(
                phase=phase,
                decision="d",
                reasoning_chain=[],
                alternatives_considered=[],
                confidence=0.5,
            )
            assert record["phase"] == phase

    def test_id_is_unique(self):
        r1 = create_reasoning_record(
            phase="analyze", decision="d1",
            reasoning_chain=[], alternatives_considered=[], confidence=0.9,
        )
        r2 = create_reasoning_record(
            phase="analyze", decision="d2",
            reasoning_chain=[], alternatives_considered=[], confidence=0.9,
        )
        assert r1["id"] != r2["id"]

    def test_returns_reasoning_record_typed_dict(self):
        record = create_reasoning_record(
            phase="analyze", decision="d",
            reasoning_chain=[], alternatives_considered=[], confidence=0.9,
        )
        assert isinstance(record, dict)


class TestTokenUsageTracking:
    """Verify token usage is tracked in reasoning records."""

    def test_default_token_usage_is_zero(self):
        record = create_reasoning_record(
            phase="analyze", decision="d",
            reasoning_chain=[], alternatives_considered=[], confidence=0.9,
        )
        assert record["token_usage"]["input_tokens"] == 0
        assert record["token_usage"]["output_tokens"] == 0
        assert record["token_usage"]["total_tokens"] == 0

    def test_token_usage_can_be_set(self):
        record = create_reasoning_record(
            phase="analyze",
            decision="d",
            reasoning_chain=[],
            alternatives_considered=[],
            confidence=0.9,
            token_usage={"input_tokens": 100,
                         "output_tokens": 50, "total_tokens": 150},
        )
        assert record["token_usage"]["input_tokens"] == 100
        assert record["token_usage"]["output_tokens"] == 50
        assert record["token_usage"]["total_tokens"] == 150

    def test_token_usage_has_required_keys(self):
        record = create_reasoning_record(
            phase="analyze", decision="d",
            reasoning_chain=[], alternatives_considered=[], confidence=0.9,
        )
        assert "input_tokens" in record["token_usage"]
        assert "output_tokens" in record["token_usage"]
        assert "total_tokens" in record["token_usage"]


class TestReasoningLogPersistence:
    """Verify reasoning logs serialize to JSON without secrets."""

    def test_serialize_reasoning_log_returns_string(self):
        log = [
            create_reasoning_record(
                phase="analyze", decision="d1",
                reasoning_chain=["step1"],
                alternatives_considered=["alt1"],
                confidence=0.9,
            )
        ]
        result = serialize_reasoning_log(log)
        assert isinstance(result, str)

    def test_serialized_log_is_valid_json(self):
        log = [
            create_reasoning_record(
                phase="analyze", decision="d1",
                reasoning_chain=["step1"],
                alternatives_considered=[],
                confidence=0.8,
            )
        ]
        result = serialize_reasoning_log(log)
        parsed = json.loads(result)
        assert isinstance(parsed, list)
        assert len(parsed) == 1

    def test_no_secrets_in_serialized_output(self):
        log = [
            create_reasoning_record(
                phase="analyze",
                decision="d1",
                reasoning_chain=["step1"],
                alternatives_considered=[],
                confidence=0.9,
                token_usage={
                    "input_tokens": 10,
                    "output_tokens": 5,
                    "total_tokens": 15,
                },
            )
        ]
        result = serialize_reasoning_log(log)
        assert "password" not in result.lower()
        assert "api_key" not in result.lower()
        assert "secret" not in result.lower()

    def test_serialized_log_preserves_all_records(self):
        log = [
            create_reasoning_record(
                phase="analyze", decision=f"decision_{i}",
                reasoning_chain=[f"step_{i}"],
                alternatives_considered=[],
                confidence=0.9,
            )
            for i in range(3)
        ]
        result = serialize_reasoning_log(log)
        parsed = json.loads(result)
        assert len(parsed) == 3

    def test_append_only_records_accumulate_across_phases(self):
        from tableau_migrate.agent.state import reasoning_log_reducer
        phase1_records = [
            create_reasoning_record(
                phase="analyze", decision="analyze decision",
                reasoning_chain=[], alternatives_considered=[], confidence=0.9,
            )
        ]
        phase2_records = [
            create_reasoning_record(
                phase="generate", decision="generate decision",
                reasoning_chain=[], alternatives_considered=[], confidence=0.8,
            )
        ]
        accumulated = reasoning_log_reducer(phase1_records, phase2_records)
        assert len(accumulated) == 2
        assert accumulated[0]["phase"] == "analyze"
        assert accumulated[1]["phase"] == "generate"

    def test_records_not_overwritten_on_retry(self):
        from tableau_migrate.agent.state import reasoning_log_reducer
        original = [
            create_reasoning_record(
                phase="generate", decision="first attempt",
                reasoning_chain=[], alternatives_considered=[], confidence=0.7,
            )
        ]
        retry = [
            create_reasoning_record(
                phase="generate", decision="retry attempt",
                reasoning_chain=[], alternatives_considered=[], confidence=0.9,
            )
        ]
        accumulated = reasoning_log_reducer(original, retry)
        assert len(accumulated) == 2
        assert any(r["decision"] == "first attempt" for r in accumulated)
        assert any(r["decision"] == "retry attempt" for r in accumulated)
