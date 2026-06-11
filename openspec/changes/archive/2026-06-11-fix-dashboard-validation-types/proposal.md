## Why

All 3 dashboards fail validation on every pipeline run, and the validate→generate retry loop wastes tokens without fixing anything. Root cause: the `validate_lookml_syntax` type checker only knows dimension/measure types, so it flags every dashboard visualization type as invalid. Additionally, two entries in `_MARK_TYPE_MAP` emit values that don't exist in Looker (`looker_single_value`, `looker_geo`), and the retry loop never passes `refinement_feedback` to the dashboard enrichment prompt — making the second LLM call identical to the first.

## What Changes

- Fix `_MARK_TYPE_MAP`: change `"text" → "single_value"` (was `looker_single_value`) and `"map"/"polygon" → "looker_map"` (was `looker_geo`). Update fallback to `looker_column`.
- Fix `validate_lookml_syntax`: add dashboard visualization types to `known_types` so valid dashboard elements stop being flagged.
- Fix dashboard enrichment prompt example: update `type: looker_bar` example to match the correct type, remove `type` from the "do not change" list so the LLM can correct types if the baseline has errors.
- Eliminate redundant dashboard retry: on refinement pass, skip dashboard re-enrichment and reuse the artifacts from the first pass — the deterministic baseline is identical and without feedback injection the LLM produces identical output.

## Capabilities

### New Capabilities

- `dashboard-retry-skip`: On refinement passes, reuse existing dashboard artifacts instead of re-running the deterministic baseline + LLM enrichment loop. Saves tokens and eliminates redundant LLM calls.

### Modified Capabilities

- `dashboard-lookml-rendering`: Two type mappings are incorrect per Looker docs — `Text → single_value` and `Map/Polygon → looker_map`.
- `validation-framework`: The LookML syntax checker's `known_types` set needs dashboard visualization types so `.dashboard.lkml` files stop producing false-positive "Unknown LookML type" errors.

## Impact

- **`src/tableau_migrate/lookml/dashboard.py`** — `_MARK_TYPE_MAP` and `_FALLBACK_VIZ_TYPE` values updated.
- **`src/tableau_migrate/agent/tools.py`** — `validate_lookml_syntax` `known_types` set expanded with dashboard viz types.
- **`src/tableau_migrate/agent/prompts.py`** — `DASHBOARD_ENRICH_SYSTEM_PROMPT` example and rules updated.
- **`src/tableau_migrate/agent/phases.py`** — `run_generate_phase` dashboard section: skip re-enrichment when `refinement_count > 0`.
- **`tests/unit/test_dashboard_renderer.py`** — type mapping assertions updated for the 2 corrected values.
- **`tests/unit/test_dashboard_generate_phase.py`** — new test for retry-skip behavior.
