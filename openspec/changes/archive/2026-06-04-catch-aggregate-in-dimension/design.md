## Context

The translator (`calculations/translator.py`) translates `SUM([Profit]) / SUM([Sales])` to `SUM(profit) / NULLIF(SUM(sales), 0)` with `status="supported"`. The renderer then checks the field's `role` to decide dimension vs measure. If Tableau marks the field as `role="dimension"` (or omits role), the SQL with aggregates ends up inside a `dimension:` block — which Looker rejects.

The validator (`agent/tools.py` `validate_lookml_syntax` and `validation/checks.py`) only checks brace balance, double-semicolons, and known types. No check exists for aggregate functions inside dimension blocks.

## Goals / Non-Goals

**Goals:**
- Prevent aggregate functions in dimension blocks at generation time (renderer and baseline).
- Add a safety-net validation check that catches any aggregates in dimensions that slip through.
- Cover the common SQL aggregate functions: `SUM`, `COUNT`, `AVG`, `MIN`, `MAX`, `COUNT_DISTINCT`.

**Non-Goals:**
- Detecting aggregate functions in custom SQL or derived tables — those have different semantics.
- Rewriting the SQL to remove aggregates — the field should simply be a measure.
- Handling `MEDIAN`, `PERCENTILE`, or other less common aggregates — can be added later.

## Decisions

### Decision 1: Detect aggregates via regex on translated SQL

Use a regex pattern `\b(SUM|COUNT|AVG|MIN|MAX|COUNT_DISTINCT)\s*\(` on the translated SQL candidate. If it matches and the field would be emitted as a dimension, override to measure.

**Alternatives considered:**
- AST-based SQL parsing — too heavy for this check; regex is sufficient for function call detection.
- Checking the original Tableau formula instead — the issue is in the translated SQL, and that's what LookML renders.

### Decision 2: Fix at source (renderer/baseline), validate as safety net

The primary fix is in `_render_calculated_field` and `_build_field_dict` — they override to measure when aggregates are detected. The validation check is a defense-in-depth layer that catches any cases the renderer might miss.

**Alternatives considered:**
- Validate-only (no renderer fix) — would require a generate→validate→fix loop, adding latency.
- Renderer-only (no validation) — misses cases where the LLM generate phase produces invalid LookML directly.

### Decision 3: Shared regex constant

Define `_AGG_FUNCTION_RE` once and import it in both the renderer and validator to avoid pattern drift.

## Risks / Trade-offs

- **False positives**: A dimension SQL containing `MIN` or `MAX` as part of a non-aggregate context (e.g., a column named `MAXIMUM_VALUE`) could match. → The regex requires `\(` after the function name, reducing false positives.
- **Role override**: Changing a field from dimension to measure may break user expectations if the Tableau role was intentional. → This is the correct LookML behavior; aggregates in dimensions are always invalid.
