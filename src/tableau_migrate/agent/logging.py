"""Run logger for the LangGraph migration agent.

Emits structured JSONL events to output_dir/logs/run_<run_id>.jsonl.
One event per line; append-friendly; machine-readable for analytics.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class RunLogger:
    """Append-only JSONL run logger.

    Creates output_dir/logs/run_<run_id>.jsonl on first emit().
    Each call to emit() appends exactly one JSON line.

    Args:
        run_id: Unique identifier for this run (e.g. a UUID string).
        output_dir: Base output directory; logs go in a ``logs/``
                    subdirectory.
    """

    def __init__(self, run_id: str, output_dir: str | Path) -> None:
        self._run_id = run_id
        self._output_dir = Path(output_dir)

    @property
    def log_path(self) -> Path:
        """Absolute path to the JSONL log file for this run."""
        return self._output_dir / "logs" / f"run_{self._run_id}.jsonl"

    def emit(self, event: dict[str, Any]) -> None:
        """Append one event as a JSON line to the log file.

        Injects ``run_id`` and ``ts`` (UTC ISO-8601) if not already
        present in the event dict.  The log directory is created on
        the first call.

        Args:
            event: Dict of event fields.  Must contain at minimum
                   ``{"event": "<event_type>"}``.
        """
        record: dict[str, Any] = {}
        if "run_id" not in event:
            record["run_id"] = self._run_id
        if "ts" not in event:
            record["ts"] = datetime.now(timezone.utc).isoformat()
        record.update(event)

        log_file = self.log_path
        log_file.parent.mkdir(parents=True, exist_ok=True)
        with log_file.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, default=str) + "\n")
