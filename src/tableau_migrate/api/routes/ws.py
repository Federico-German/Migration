"""Routes: WebSocket /ws/migrate/{id}.

Tails the events.jsonl file written by the background migration task and
forwards events to the WebSocket client. This avoids running a second
pipeline instance concurrently with the background task.
"""
from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from tableau_migrate.api.routes.migrations import EVENTS_FILE

log = logging.getLogger(__name__)

_POLL_INTERVAL = 0.25


router = APIRouter()


def _node_to_phase(node_name: str) -> str | None:
    """Map a LangGraph node name to a UI phase label."""
    for key, phase in (
        ("ingest", "ingest"),
        ("classify", "analyze"),
        ("enrich", "analyze"),
        ("analyze", "analyze"),
        ("plan", "decide"),
        ("decide", "decide"),
        ("lookml", "generate"),
        ("generate", "generate"),
        ("refine", "generate"),
        ("validate", "validate"),
    ):
        if key in node_name.lower():
            return phase
    return None


@router.websocket("/ws/migrate/{run_id}")
async def ws_migrate(run_id: str, websocket: WebSocket) -> None:
    """Tail events.jsonl and forward progress events to the WS client."""
    await websocket.accept()

    output_root = Path(websocket.app.state.output_root)
    run_dir = output_root / run_id

    if not run_dir.exists():
        await websocket.send_json(
            {"type": "error", "message": f"Run '{run_id}' not found"}
        )
        await websocket.close()
        return

    events_path = run_dir / EVENTS_FILE
    complete_marker = run_dir / ".complete"
    failed_marker = run_dir / ".failed"

    try:
        # Wait up to 10 s for the events file to appear
        for _ in range(40):
            if events_path.exists():
                break
            await asyncio.sleep(0.25)

        if not events_path.exists():
            status = "failed" if failed_marker.exists() else "unknown"
            await websocket.send_json(
                {"type": "error",
                 "message": f"No events from pipeline (status: {status})"}
            )
            await websocket.close()
            return

        offset = 0
        current_phase: str | None = None

        while True:
            text = events_path.read_text(encoding="utf-8")
            lines = text.splitlines()

            for line in lines[offset:]:
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue

                etype = event.get("type")

                if etype == "done":
                    await websocket.send_json(
                        {"phase": "validate",
                         "status": "complete",
                         "final": True}
                    )
                    return

                if etype == "error":
                    await websocket.send_json(
                        {"type": "error",
                         "message": event.get("message", "Pipeline error")}
                    )
                    return

                if etype == "log":
                    await websocket.send_json(
                        {"type": "log",
                         "message": event.get("message", "")}
                    )

                if etype == "node":
                    node_name = event.get("node", "")
                    phase = _node_to_phase(node_name)
                    if phase and phase != current_phase:
                        if current_phase:
                            await websocket.send_json(
                                {"phase": current_phase,
                                 "status": "complete"}
                            )
                        current_phase = phase
                        await websocket.send_json(
                            {"phase": phase, "status": "running"}
                        )
                    await websocket.send_json(
                        {"type": "log",
                         "message": f"[{node_name}] processing…"}
                    )

            offset = len(lines)

            if complete_marker.exists() or failed_marker.exists():
                # Drain any lines written just before the marker
                await asyncio.sleep(0.1)
                text = events_path.read_text(encoding="utf-8")
                for line in text.splitlines()[offset:]:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if event.get("type") == "done":
                        await websocket.send_json(
                            {"phase": "validate",
                             "status": "complete",
                             "final": True}
                        )
                        return

                if failed_marker.exists():
                    await websocket.send_json(
                        {"type": "error", "message": "Migration failed"}
                    )
                else:
                    await websocket.send_json(
                        {"phase": "validate",
                         "status": "complete",
                         "final": True}
                    )
                return

            await asyncio.sleep(_POLL_INTERVAL)

    except WebSocketDisconnect:
        pass
    except Exception as exc:
        log.exception("WS handler error for run %s", run_id)
        try:
            await websocket.send_json(
                {"type": "error", "message": str(exc)}
            )
        except Exception:
            pass
    finally:
        try:
            await websocket.close()
        except Exception:
            pass
