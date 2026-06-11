## Context

The generate phase writes dashboard `.lkml` files directly into `output_dir/lookml/dashboards/`. Later, `write_run_artifacts` iterates `lkml_artifacts` (keyed by paths relative to `output_dir`) and writes each to `output_dir/lookml/<key>`. Because the key already starts with `lookml/dashboards/…`, the final write path becomes `output_dir/lookml/lookml/dashboards/…` — a second copy.

The API endpoint `GET /api/migrations/{id}/lookml` uses `rglob("*.lkml")` under the `lookml/` directory, so it returns both copies. The `CodePreview` component renders every key in the sidebar, producing duplicate entries.

Views do not have this problem because they are written to `output_dir/{name}.view.lkml` (outside `lookml/`), so `_extract_lkml_artifacts` produces a flat key like `{name}.view.lkml`, and `write_run_artifacts` places a single copy at `output_dir/lookml/{name}.view.lkml`.

```
CURRENT (buggy):

generate phase writes to:
  output_dir/lookml/dashboards/sales_deep_dive.dashboard.lkml   ← copy 1

_extract_lkml_artifacts produces key:
  "lookml/dashboards/sales_deep_dive.dashboard.lkml"

write_run_artifacts writes to:
  output_dir / "lookml" / "lookml/dashboards/sales_deep_dive.dashboard.lkml"  ← copy 2

API rglob finds BOTH → UI shows duplicates
```

## Goals / Non-Goals

**Goals:**
- Eliminate duplicate dashboard files so the lookml API returns each dashboard exactly once.
- Align dashboard output path convention with the existing view convention.
- Add a regression test.

**Non-Goals:**
- Changing dashboard rendering logic, LLM enrichment, or prompt content.
- Restructuring view output paths.
- Changing the `_working/dashboards_baseline/` path (those are internal working files, not served by the API).

## Decisions

### Decision 1: Move dashboard generation output outside `lookml/`

Change `dashboards_dir` in `run_generate_phase` from `Path(output_dir) / "lookml" / "dashboards"` to `Path(output_dir) / "dashboards"`.

This aligns with how views are generated (`output_dir/{name}.view.lkml`). The `_extract_lkml_artifacts` function will then produce the key `dashboards/{name}.dashboard.lkml`, and `write_run_artifacts` will write the single final copy to `output_dir/lookml/dashboards/{name}.dashboard.lkml`.

**Alternative considered**: Strip the `lookml/` prefix in `_extract_lkml_artifacts` or guard against double-nesting in `write_run_artifacts`. Rejected because it would be a downstream workaround rather than fixing the root cause, and it would leave orphan files at `output_dir/lookml/dashboards/` from the generate phase.

```
FIXED:

generate phase writes to:
  output_dir/dashboards/sales_deep_dive.dashboard.lkml

_extract_lkml_artifacts produces key:
  "dashboards/sales_deep_dive.dashboard.lkml"

write_run_artifacts writes to:
  output_dir / "lookml" / "dashboards/sales_deep_dive.dashboard.lkml"  ← single copy

API rglob finds ONE → UI shows no duplicates
```

### Decision 2: Update the LLM prompt path accordingly

The `final_path` variable used in the enrichment prompt and the `artifacts` dict key must also use the new directory. This is automatic since `final_path = str(dashboards_dir / f"{db.name}.dashboard.lkml")` derives from `dashboards_dir`.

## Risks / Trade-offs

- **[Risk] Existing run outputs on disk still have the old nested structure** → No mitigation needed; old runs are read-only snapshots. New runs will be correct. The extra `lookml/lookml/` directory in old runs is harmless (just extra files).
- **[Risk] Tests that assert on exact dashboard output paths** → Update any such assertions. Low risk — the path is constructed, not hardcoded in many places.
