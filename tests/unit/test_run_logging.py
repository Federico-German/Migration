"""Tests for RunLogger (Task 1 — RED phase)."""
import json


class TestRunLoggerFileCreation:
    """1.1 — Log directory and file are created on first emit."""

    def test_log_dir_created_on_first_emit(self, tmp_path):
        from tableau_migrate.agent.logging import RunLogger

        logger = RunLogger(run_id="abc123", output_dir=tmp_path)
        logger.emit({"event": "run_start"})

        assert (tmp_path / "logs").is_dir()

    def test_log_file_path_uses_run_id(self, tmp_path):
        from tableau_migrate.agent.logging import RunLogger

        logger = RunLogger(run_id="abc123", output_dir=tmp_path)
        logger.emit({"event": "run_start"})

        assert (tmp_path / "logs" / "run_abc123.jsonl").exists()

    def test_log_file_not_created_before_first_emit(self, tmp_path):
        from tableau_migrate.agent.logging import RunLogger

        RunLogger(run_id="abc123", output_dir=tmp_path)

        assert not (tmp_path / "logs").exists()


class TestRunLoggerEmit:
    """1.2 — emit() writes exactly one valid JSON line per call."""

    def test_single_emit_writes_one_line(self, tmp_path):
        from tableau_migrate.agent.logging import RunLogger

        logger = RunLogger(run_id="r1", output_dir=tmp_path)
        logger.emit({"event": "run_start"})

        log = tmp_path / "logs" / "run_r1.jsonl"
        lines = log.read_text().splitlines()
        assert len(lines) == 1

    def test_two_emits_write_two_lines(self, tmp_path):
        from tableau_migrate.agent.logging import RunLogger

        logger = RunLogger(run_id="r2", output_dir=tmp_path)
        logger.emit({"event": "phase_start", "phase": "ingest"})
        logger.emit(
            {"event": "phase_end", "phase": "ingest", "duration_ms": 10})

        log = tmp_path / "logs" / "run_r2.jsonl"
        lines = log.read_text().splitlines()
        assert len(lines) == 2

    def test_each_line_is_valid_json(self, tmp_path):
        from tableau_migrate.agent.logging import RunLogger

        logger = RunLogger(run_id="r3", output_dir=tmp_path)
        logger.emit({"event": "run_start"})
        logger.emit({"event": "run_end", "duration_ms": 100})

        log = tmp_path / "logs" / "run_r3.jsonl"
        lines = log.read_text().splitlines()
        for line in lines:
            parsed = json.loads(line)
            assert isinstance(parsed, dict)

    def test_emit_injects_run_id_automatically(self, tmp_path):
        from tableau_migrate.agent.logging import RunLogger

        logger = RunLogger(run_id="myrun", output_dir=tmp_path)
        logger.emit({"event": "run_start"})

        log = tmp_path / "logs" / "run_myrun.jsonl"
        line = log.read_text().splitlines()[0]
        parsed = json.loads(line)
        assert parsed["run_id"] == "myrun"

    def test_emit_injects_ts_automatically(self, tmp_path):
        from tableau_migrate.agent.logging import RunLogger

        logger = RunLogger(run_id="r4", output_dir=tmp_path)
        logger.emit({"event": "run_start"})

        log = tmp_path / "logs" / "run_r4.jsonl"
        line = log.read_text().splitlines()[0]
        parsed = json.loads(line)
        assert "ts" in parsed
        assert isinstance(parsed["ts"], str)
        assert len(parsed["ts"]) > 0

    def test_emit_does_not_double_stamp_existing_ts(self, tmp_path):
        from tableau_migrate.agent.logging import RunLogger

        logger = RunLogger(run_id="r5", output_dir=tmp_path)
        logger.emit({"event": "run_start", "ts": "2026-01-01T00:00:00+00:00"})

        log = tmp_path / "logs" / "run_r5.jsonl"
        line = log.read_text().splitlines()[0]
        parsed = json.loads(line)
        assert parsed["ts"] == "2026-01-01T00:00:00+00:00"

    def test_emit_does_not_double_stamp_existing_run_id(self, tmp_path):
        from tableau_migrate.agent.logging import RunLogger

        logger = RunLogger(run_id="r6", output_dir=tmp_path)
        logger.emit({"event": "run_start", "run_id": "override"})

        log = tmp_path / "logs" / "run_r6.jsonl"
        line = log.read_text().splitlines()[0]
        parsed = json.loads(line)
        assert parsed["run_id"] == "override"

    def test_event_fields_preserved(self, tmp_path):
        from tableau_migrate.agent.logging import RunLogger

        logger = RunLogger(run_id="r7", output_dir=tmp_path)
        logger.emit(
            {"event": "phase_end", "phase": "analyze", "duration_ms": 4200})

        log = tmp_path / "logs" / "run_r7.jsonl"
        line = log.read_text().splitlines()[0]
        parsed = json.loads(line)
        assert parsed["event"] == "phase_end"
        assert parsed["phase"] == "analyze"
        assert parsed["duration_ms"] == 4200


class TestRunLoggerAppend:
    """1.3 — Multiple logger instances with same run_id append to same file."""

    def test_appends_across_emits(self, tmp_path):
        from tableau_migrate.agent.logging import RunLogger

        logger = RunLogger(run_id="r8", output_dir=tmp_path)
        for i in range(5):
            logger.emit({"event": "tick", "i": i})

        lines = (tmp_path / "logs" / "run_r8.jsonl").read_text().splitlines()
        assert len(lines) == 5

    def test_log_path_property(self, tmp_path):
        from tableau_migrate.agent.logging import RunLogger

        logger = RunLogger(run_id="r9", output_dir=tmp_path)
        assert logger.log_path == tmp_path / "logs" / "run_r9.jsonl"

    def test_output_dir_as_string(self, tmp_path):
        from tableau_migrate.agent.logging import RunLogger

        logger = RunLogger(run_id="r10", output_dir=str(tmp_path))
        logger.emit({"event": "run_start"})
        assert (tmp_path / "logs" / "run_r10.jsonl").exists()
