"""Run the migration agent on the Salesforce Open Pipeline workbook."""
import json
import uuid
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from tableau_migrate.agent.hitl import build_auto_graph  # noqa: E402
from tableau_migrate.agent.logging import RunLogger  # noqa: E402

INPUT = "tests/fixtures/salesforce_open_pipeline.twbx"
OUTPUT = "/tmp/sf_pipeline_output"

run_id = str(uuid.uuid4())
run_logger = RunLogger(run_id=run_id, output_dir=OUTPUT)

run_logger.emit({
    "event": "run_start",
    "input_path": INPUT,
    "output_dir": OUTPUT,
    "mode": "auto",
})

state = {
    "input_path": INPUT,
    "output_dir": OUTPUT,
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

print(f"Starting migration: {INPUT}")
print(f"Output dir:         {OUTPUT}")
print(f"Run log:            {run_logger.log_path}")
print("-" * 60)

graph = build_auto_graph()
result = graph.invoke(state)

run_logger.emit({
    "event": "run_end",
    "needs_refinement": result.get("needs_refinement", False),
    "refinement_count": result.get("refinement_count", 0),
    "validation_results": result.get("validation_results", []),
    "artifacts_written": list(
        result.get("generated_artifacts", {}).keys()
    ),
})

print("\n=== RESULTS ===")
print(f"Needs refinement:  {result.get('needs_refinement')}")
print(f"Refinement count:  {result.get('refinement_count')}")
print(f"Reasoning records: {len(result.get('reasoning_log', []))}")

artifacts = list(result.get("generated_artifacts", {}).keys())
print(f"Artifacts written: {len(artifacts)}")
for a in artifacts:
    print(f"  - {a}")

print("\n=== VALIDATION ===")
for v in result.get("validation_results", []):
    status = "OK" if v.get("valid") else "ERRORS"
    print(f"  [{status}] {v.get('file', 'unknown')}")
    for err in v.get("errors", []):
        print(f"         {err}")

inv = result.get("raw_inventory", {})
print("\n=== INVENTORY ===")
print(f"  Datasources: {len(inv.get('datasources', []))}")
print(f"  Worksheets:  {len(inv.get('worksheets', []))}")
for w in inv.get("warnings", []):
    print(f"  WARNING: {w}")

sm = result.get("semantic_model", {})
views = sm.get("views", [])
print(f"\n=== SEMANTIC MODEL ({len(views)} views) ===")
all_fields = [f for v in views for f in v.get("fields", [])]
described = [f for f in all_fields if f.get("description")]
print(f"  Description coverage: {len(described)}/{len(all_fields)} fields")
for v in views:
    fields = v.get("fields", [])
    risky = [f for f in fields if f.get("migration_risk") != "low"]
    needs_review = [f for f in fields if f.get("needs_human_review")]
    v_described = [f for f in fields if f.get("description")]
    print(f"  view: {v.get('name')} — {len(fields)} fields, "
          f"{len(v_described)} described, "
          f"{len(risky)} risky, {len(needs_review)} need review")

out_path = Path(OUTPUT) / "migration_summary.json"
out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_text(json.dumps({
    "run_id": run_id,
    "log": str(run_logger.log_path),
    "needs_refinement": result.get("needs_refinement"),
    "refinement_count": result.get("refinement_count"),
    "description_coverage": {
        "described": len(described),
        "total": len(all_fields),
    },
    "artifacts": artifacts,
    "validation_results": result.get("validation_results", []),
    "semantic_model_views": [
        {
            "name": v.get("name"),
            "field_count": len(v.get("fields", [])),
            "risky_fields": [
                f.get("name") for f in v.get("fields", [])
                if f.get("migration_risk") != "low"
            ],
            "needs_review": [
                f.get("name") for f in v.get("fields", [])
                if f.get("needs_human_review")
            ],
        }
        for v in views
    ],
}, indent=2, default=str))

print(f"\nFull summary:  {out_path}")
print(f"Run log:       {run_logger.log_path}")
