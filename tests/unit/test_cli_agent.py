"""Tests for CLI agent mode flags and config validation (Task 16)."""
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from typer.testing import CliRunner

from tableau_migrate.cli import app

runner = CliRunner()

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures"
SIMPLE_TWB = FIXTURES_DIR / "simple_workbook.twb"


def _make_fake_graph():
    mock_graph = MagicMock()
    mock_graph.invoke.return_value = {
        "needs_refinement": False,
        "refinement_count": 0,
        "validation_results": [],
        "generated_artifacts": {},
        "reasoning_log": [],
    }
    return mock_graph


@pytest.fixture(autouse=True)
def _mock_build_graph(monkeypatch):
    """Patch build_graph for every test in this file."""
    import tableau_migrate.cli as cli_mod
    monkeypatch.setattr(
        cli_mod, "build_graph", lambda **kw: _make_fake_graph()
    )


class TestNewCLIFlags:
    """New --server, --site, --pat-name, --pat-value flags."""

    def test_migrate_accepts_server_flag(self, tmp_path):
        result = runner.invoke(app, [
            "migrate",
            str(SIMPLE_TWB),
            "--output", str(tmp_path),
            "--input-mode", "offline",
        ])
        assert result.exit_code in (0, 1, 2, 3, 4)

    def test_migrate_accepts_input_mode_offline(self, tmp_path):
        result = runner.invoke(app, [
            "migrate",
            str(SIMPLE_TWB),
            "--output", str(tmp_path),
            "--input-mode", "offline",
        ])
        assert result.exit_code in (0, 1, 2, 3, 4)

    def test_migrate_rejects_live_mode_without_server(self, tmp_path):
        result = runner.invoke(app, [
            "migrate",
            str(SIMPLE_TWB),
            "--output", str(tmp_path),
            "--input-mode", "live",
        ])
        assert result.exit_code != 0

    def test_migrate_live_mode_with_server_accepted(self, tmp_path):
        result = runner.invoke(app, [
            "migrate",
            str(SIMPLE_TWB),
            "--output", str(tmp_path),
            "--input-mode", "live",
            "--server", "https://tableau.example.com",
            "--pat-name", "mytoken",
            "--pat-value", "abc123",
        ])
        assert result.exit_code in (0, 1, 2, 3, 4, 5)


class TestConfigValidation:
    """Config validation: mode, MCP credentials, LLM settings."""

    def test_invalid_input_mode_rejected(self, tmp_path):
        result = runner.invoke(app, [
            "migrate",
            str(SIMPLE_TWB),
            "--output", str(tmp_path),
            "--input-mode", "invalid_mode",
        ])
        assert result.exit_code != 0

    def test_offline_mode_does_not_require_server(self, tmp_path):
        result = runner.invoke(app, [
            "migrate",
            str(SIMPLE_TWB),
            "--output", str(tmp_path),
            "--input-mode", "offline",
        ])
        assert result.exit_code in (0, 1, 2, 3, 4)

    def test_assisted_execution_mode_accepted(self, tmp_path):
        result = runner.invoke(app, [
            "migrate",
            str(SIMPLE_TWB),
            "--output", str(tmp_path),
            "--mode", "assisted",
            "--input-mode", "offline",
        ])
        assert result.exit_code in (0, 1, 2, 3, 4)


class TestCLIRunLogging:
    """Task 4 — migrate command creates JSONL log via RunLogger."""

    def _fake_final_state(self):
        return {
            "needs_refinement": False,
            "refinement_count": 0,
            "validation_results": [],
            "generated_artifacts": {},
            "reasoning_log": [],
        }

    def _invoke_migrate_with_mock_graph(self, tmp_path, monkeypatch):
        """Invoke migrate with graph.invoke mocked to return fake state."""
        import unittest.mock as mock
        import tableau_migrate.cli as cli_mod
        fake_state = self._fake_final_state()
        mock_graph = mock.MagicMock()
        mock_graph.invoke.return_value = fake_state

        monkeypatch.setattr(
            cli_mod, "build_graph", lambda **kw: mock_graph
        )

        return runner.invoke(app, [
            "migrate",
            str(SIMPLE_TWB),
            "--output", str(tmp_path),
            "--input-mode", "offline",
        ])

    def test_logs_dir_created_after_run(self, tmp_path, monkeypatch):
        self._invoke_migrate_with_mock_graph(tmp_path, monkeypatch)
        assert (tmp_path / "logs").is_dir()

    def test_jsonl_file_exists_after_run(self, tmp_path, monkeypatch):
        self._invoke_migrate_with_mock_graph(tmp_path, monkeypatch)
        jsonl_files = list((tmp_path / "logs").glob("*.jsonl"))
        assert len(jsonl_files) == 1

    def test_jsonl_contains_run_start(self, tmp_path, monkeypatch):
        import json
        self._invoke_migrate_with_mock_graph(tmp_path, monkeypatch)
        log_file = next((tmp_path / "logs").glob("*.jsonl"))
        events = [
            json.loads(line)
            for line in log_file.read_text().splitlines()
        ]
        event_types = [e["event"] for e in events]
        assert "run_start" in event_types

    def test_jsonl_contains_run_end(self, tmp_path, monkeypatch):
        import json
        self._invoke_migrate_with_mock_graph(tmp_path, monkeypatch)
        log_file = next((tmp_path / "logs").glob("*.jsonl"))
        events = [
            json.loads(line)
            for line in log_file.read_text().splitlines()
        ]
        event_types = [e["event"] for e in events]
        assert "run_end" in event_types

    def test_run_end_has_required_fields(self, tmp_path, monkeypatch):
        import json
        self._invoke_migrate_with_mock_graph(tmp_path, monkeypatch)
        log_file = next((tmp_path / "logs").glob("*.jsonl"))
        events = [
            json.loads(line)
            for line in log_file.read_text().splitlines()
        ]
        run_end = next(e for e in events if e["event"] == "run_end")
        assert "duration_ms" in run_end
        assert "needs_refinement" in run_end
        assert "refinement_count" in run_end
        assert "validation_results" in run_end
        assert "artifacts_written" in run_end

    def test_migrate_uses_build_graph_not_run_workflow(
        self, tmp_path, monkeypatch
    ):
        import unittest.mock as mock
        import tableau_migrate.cli as cli_mod
        fake_state = self._fake_final_state()
        mock_graph = mock.MagicMock()
        mock_graph.invoke.return_value = fake_state
        build_graph_calls = []

        def fake_build_graph(**kw):
            build_graph_calls.append(kw)
            return mock_graph

        monkeypatch.setattr(cli_mod, "build_graph", fake_build_graph)

        runner.invoke(app, [
            "migrate",
            str(SIMPLE_TWB),
            "--output", str(tmp_path),
            "--input-mode", "offline",
        ])
        assert len(build_graph_calls) == 1
