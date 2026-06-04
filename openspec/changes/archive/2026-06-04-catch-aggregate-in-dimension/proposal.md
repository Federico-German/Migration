## Why

When a Tableau calculated field with an aggregate function (e.g., `SUM([Profit]) / SUM([Sales])`) has `role="dimension"` or no explicit role, the renderer emits it as a `dimension:` block with aggregate SQL. This is invalid LookML — Looker rejects aggregate functions (SUM, COUNT, AVG, MIN, MAX) inside dimensions. The validator does not catch this either, so invalid LookML passes validation and only fails at query time in Looker.

## What Changes

- **Detect aggregate functions in translated SQL** and force fields containing them to be emitted as `measure:` blocks regardless of the original Tableau role.
- **Add a validation check** that scans dimension blocks for aggregate function calls and reports them as errors.
- **Apply the same fix in the agent baseline builder** so the deterministic baseline also correctly classifies aggregate-containing fields as measures.

## Capabilities

### New Capabilities
- `aggregate-dimension-guard`: Detection and prevention of aggregate functions in LookML dimension blocks, both at generation time (renderer/baseline) and at validation time.

### Modified Capabilities
- `validation-framework`: Add a new validation check that detects aggregate functions inside dimension blocks in generated LookML.

## Impact

- **Renderer**: `lookml/renderer.py` `_render_calculated_field` must check for aggregate functions in the SQL and emit `measure:` instead of `dimension:`.
- **Baseline**: `agent/baseline.py` `_build_field_dict` should detect aggregates in translated SQL and override lookml_type to `measure`.
- **Validator**: `validation/checks.py` gains a new `check_no_aggregates_in_dimensions` function.
- **Validator runner**: `validation/runner.py` must call the new check.
- **Agent validator**: `agent/tools.py` `validate_lookml_syntax` should also detect this pattern.
- **Tests**: New test cases for aggregate-in-dimension detection and correction.
