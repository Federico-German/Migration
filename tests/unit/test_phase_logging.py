"""Task 3 RED tests — ingest and validate phase logger instrumentation."""
from pathlib import Path
from unittest.mock import MagicMock

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures"
SIMPLE_TWB = FIXTURES_DIR / "simple_workbook.twb"


def _make_mock_logger():
    logger = MagicMock()
    logger.emit = MagicMock()
    return logger


class TestIngestPhaseLogging:
    """run_ingest_phase emits phase_start / phase_end events."""

    def test_phase_start_emitted(self):
        from tableau_migrate.agent.phases import run_ingest_phase

        logger = _make_mock_logger()
        state = {
            "input_path": str(SIMPLE_TWB),
            "config": {"run_logger": logger},
        }
        run_ingest_phase(state)
        events = [c[0][0]["event"] for c in logger.emit.call_args_list]
        assert "phase_start" in events

    def test_phase_end_emitted(self):
        from tableau_migrate.agent.phases import run_ingest_phase

        logger = _make_mock_logger()
        state = {
            "input_path": str(SIMPLE_TWB),
            "config": {"run_logger": logger},
        }
        run_ingest_phase(state)
        events = [c[0][0]["event"] for c in logger.emit.call_args_list]
        assert "phase_end" in events

    def test_phase_end_has_duration_ms(self):
        from tableau_migrate.agent.phases import run_ingest_phase

        logger = _make_mock_logger()
        state = {
            "input_path": str(SIMPLE_TWB),
            "config": {"run_logger": logger},
        }
        run_ingest_phase(state)
        phase_end = [
            c[0][0] for c in logger.emit.call_args_list
            if c[0][0].get("event") == "phase_end"
        ]
        assert phase_end[0]["duration_ms"] >= 0

    def test_phase_name_is_ingest(self):
        from tableau_migrate.agent.phases import run_ingest_phase

        logger = _make_mock_logger()
        state = {
            "input_path": str(SIMPLE_TWB),
            "config": {"run_logger": logger},
        }
        run_ingest_phase(state)
        for call in logger.emit.call_args_list:
            evt = call[0][0]
            if evt["event"] in ("phase_start", "phase_end"):
                assert evt.get("phase") == "ingest"

    def test_no_logger_does_not_raise(self):
        from tableau_migrate.agent.phases import run_ingest_phase

        state = {
            "input_path": str(SIMPLE_TWB),
            "config": {},
        }
        result = run_ingest_phase(state)
        assert "raw_inventory" in result


class TestValidatePhaseLogging:
    """run_validate_phase emits phase_start / phase_end events."""

    def _make_state(self, artifacts=None):
        return {
            "generated_artifacts": artifacts or {
                "orders.view.lkml": (
                    "view: orders {\n"
                    "  sql_table_name: public.orders ;;\n"
                    "}"
                ),
            },
            "refinement_count": 0,
            "config": {},
        }

    def test_phase_start_emitted(self):
        from tableau_migrate.agent.phases import run_validate_phase

        logger = _make_mock_logger()
        state = self._make_state()
        state["config"]["run_logger"] = logger
        run_validate_phase(state)
        events = [c[0][0]["event"] for c in logger.emit.call_args_list]
        assert "phase_start" in events

    def test_phase_end_emitted(self):
        from tableau_migrate.agent.phases import run_validate_phase

        logger = _make_mock_logger()
        state = self._make_state()
        state["config"]["run_logger"] = logger
        run_validate_phase(state)
        events = [c[0][0]["event"] for c in logger.emit.call_args_list]
        assert "phase_end" in events

    def test_phase_end_has_files_checked(self):
        from tableau_migrate.agent.phases import run_validate_phase

        logger = _make_mock_logger()
        state = self._make_state()
        state["config"]["run_logger"] = logger
        run_validate_phase(state)
        phase_end = [
            c[0][0] for c in logger.emit.call_args_list
            if c[0][0].get("event") == "phase_end"
        ]
        assert "files_checked" in phase_end[0]
        assert phase_end[0]["files_checked"] == 1

    def test_phase_end_has_errors_found(self):
        from tableau_migrate.agent.phases import run_validate_phase

        logger = _make_mock_logger()
        state = self._make_state()
        state["config"]["run_logger"] = logger
        run_validate_phase(state)
        phase_end = [
            c[0][0] for c in logger.emit.call_args_list
            if c[0][0].get("event") == "phase_end"
        ]
        assert "errors_found" in phase_end[0]
        assert isinstance(phase_end[0]["errors_found"], int)

    def test_phase_name_is_validate(self):
        from tableau_migrate.agent.phases import run_validate_phase

        logger = _make_mock_logger()
        state = self._make_state()
        state["config"]["run_logger"] = logger
        run_validate_phase(state)
        for call in logger.emit.call_args_list:
            evt = call[0][0]
            if evt["event"] in ("phase_start", "phase_end"):
                assert evt.get("phase") == "validate"

    def test_no_logger_does_not_raise(self):
        from tableau_migrate.agent.phases import run_validate_phase

        state = self._make_state()
        result = run_validate_phase(state)
        assert "validation_results" in result
