"""Smoke test: invoke the full LangGraph agent on simple_workbook.twb."""
import json
import os
import uuid
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from tableau_migrate.agent.hitl import build_auto_graph  # noqa: E402
from tableau_migrate.agent.logging import RunLogger  # noqa: E402

SIMPLE_TWB = "tests/fixtures/simple_workbook.twb"
OUTPUT_DIR = "/tmp/smoke_output"

run_id = str(uuid.uuid4())
run_logger = RunLogger(run_id=run_id, output_dir=OUTPUT_DIR)
run_logger.emit({
    "event": "run_start",
    "input_path": SIMPLE_TWB,
    "output_dir": OUTPUT_DIR,
    "mode": "auto",
})

state = {
    "input_path": SIMPLE_TWB,
    "output_dir": OUTPUT_DIR,
    "mode": "auto",
    "config": {"run_logger": run_logger},
    "raw_inventory": {},
    "semantic_model": {},
    "reasoning_log": [],
    "migration_plan": {},
    "generated_artifacts": {},
    "validation_results": [],
    "needs_refinement": False,
    "refinement_feedback": "",
    "refinement_count": 0,
    "pending_human_decisions": [],
    "human_responses": [],
    "messages": [],
}

graph = build_auto_graph()
result = graph.invoke(state)

output = {
    "raw_inventory_summary": {
        "datasources": len(result.get("raw_inventory", {}).get("datasources", [])),
        "worksheets": len(result.get("raw_inventory", {}).get("worksheets", [])),
        "warnings": result.get("raw_inventory", {}).get("warnings", []),
    },
    "semantic_model": result.get("semantic_model", {}),
    "generated_artifacts": {
        k: v[:500] for k, v in result.get("generated_artifacts", {}).items()
    },
    "validation": {
        "needs_refinement": result.get("needs_refinement"),
        "refinement_count": result.get("refinement_count"),
        "results": result.get("validation_results", []),
    },
    "reasoning_log_count": len(result.get("reasoning_log", [])),
}

run_logger.emit({
    "event": "run_end",
    "needs_refinement": result.get("needs_refinement", False),
    "refinement_count": result.get("refinement_count", 0),
    "validation_results": result.get("validation_results", []),
    "artifacts_written": list(
        result.get("generated_artifacts", {}).keys()
    ),
})

out_path = Path("/tmp/smoke_result.json")
out_path.write_text(json.dumps(output, indent=2, default=str))
print(f"Smoke test complete. Results written to {out_path}")
print(f"Run log:             {run_logger.log_path}")
print(json.dumps(output, indent=2, default=str)[:2000])
