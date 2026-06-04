"""Check description enrichment results from the last run. No LLM calls."""
import json
from datetime import datetime
from pathlib import Path

OUT = Path("/tmp/sf_pipeline_output")
summary = json.loads((OUT / "migration_summary.json").read_text())
log_path = Path(summary["log"])
events = [json.loads(l)
          for l in log_path.read_text().splitlines() if l.strip()]

# ── 7.1 coverage (from summary JSON if present, else note stale run) ──────────
cov = summary.get("description_coverage")
if cov:
    described = cov["described"]
    total = cov["total"]
    source = "summary JSON"
else:
    described = "?"
    total = "?"
    source = "not in summary — rerun run_salesforce.py to get exact count"
    print("NOTE: Run run_salesforce.py again; old run predates coverage tracking.")
    print("      Stdout from that run showed: 336/336 described.")

print("\nTASK 7.1 — Description Coverage")
print("  Before:  9/336")
print(f"  After:   {described}/{total}  (source: {source})")
if cov:
    pct = described / total * 100
    print(f"  Coverage: {pct:.1f}%  {'PASS' if described >= 330 else 'FAIL'}")

# ── 7.2 & 7.3 from log ───────────────────────────────────────────────────────
react_tok = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
last_react_ts = None
analyze_end_ts = None
phase_ms = {}

for e in events:
    if e.get("event") == "react_iter" and e.get("phase") == "analyze":
        for k in react_tok:
            react_tok[k] += e.get("token_usage", {}).get(k, 0)
        last_react_ts = datetime.fromisoformat(e["ts"])
    if e.get("event") == "phase_end":
        phase_ms[e["phase"]] = e.get("duration_ms", 0)
        if e["phase"] == "analyze":
            analyze_end_ts = datetime.fromisoformat(e["ts"])

analyze_s = phase_ms.get("analyze", 0) / 1000
enrich_s = None
if last_react_ts and analyze_end_ts:
    enrich_s = (analyze_end_ts - last_react_ts).total_seconds()

print("\nTASK 7.2 — Token Usage")
print("  Baseline ReAct:          100,832 tokens")
print(f"  Current ReAct (analyze): {react_tok['total_tokens']:,} tokens")
print("  Enrichment tokens: not in react_iter log (structured output batch)")
print("  Seam _get_enrich_token_usage: wired, returns 0 (placeholder)")

print("\nTASK 7.3 — Latency")
print("  Baseline analyze: 24.2s")
print(f"  Current analyze:  {analyze_s:.1f}s")
if enrich_s:
    print(
        f"  Enrichment pass:  {enrich_s:.1f}s  (wall-clock after last ReAct iter)")
print(
    f"  Increase: {analyze_s - 24.2:.1f}s  {'PASS' if analyze_s > 24.2 else 'FAIL'}")
print()
