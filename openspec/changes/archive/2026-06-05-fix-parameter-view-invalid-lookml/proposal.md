## Why

Tableau parameters are runtime user-input variables — they have no backing database table. When the agent pipeline processes a workbook with a `Parameters` datasource (e.g. any Superstore-based workbook), it generates a `parameters.view.lkml` file that fails LookML compilation:

```lookml
view: parameters {
  sql_table_name: Parameters ;;   -- non-existent table

  measure: parameter_1 {
    type: sum                      -- wrong block type
    sql: ${TABLE}.parameter_1 ;;  -- no column to reference
  }
}
```

This is a P1 bug: **any LookML project that includes this file will fail to compile**.

The root cause is a three-part gap in the agent pipeline (baseline → analyze → generate):

1. **`baseline.py`** always emits `"sql_table_name": view_name` — it has no guard for parameter-only datasources, unlike the deterministic renderer which correctly suppresses `sql_table_name` when all fields are parameters.
2. **`ViewSchema`** in `schemas.py` has no `sql_table_name` field, so Pydantic silently strips it when the analyze phase validates the store model. The generate phase then receives a view dict with no table signal — and the `GENERATE_SYSTEM_PROMPT` template, which hardcodes `sql_table_name` as mandatory, causes the LLM to invent one.
3. **`GENERATE_SYSTEM_PROMPT`** has no rule covering parameter-only views and no instruction to use `parameter:` blocks instead of `dimension:`/`measure:`.

The deterministic renderer (`render_view`) already handles this correctly via the `all_params` guard, but the agent pipeline never calls `render_view` — it routes through `baseline.py → LLM`.

## What Changes

- **`baseline.py`**: Add `all_params` guard — set `sql_table_name = None` when all fields in a datasource have `is_parameter=True` (mirrors the renderer's existing logic).
- **`schemas.py`** (`ViewSchema`): Add `sql_table_name: Optional[str] = None` so the baseline→analyze→generate contract carries the absence of a backing table explicitly.
- **`prompts.py`** (`GENERATE_SYSTEM_PROMPT`): Add an explicit rule: when all fields in a view have `is_parameter=True`, omit `sql_table_name` and render only `parameter:` blocks — never `dimension:` or `measure:`.

## Capabilities

### New Capabilities

_(none)_

### Modified Capabilities

- `llm-lookml-generation`: Add scenario — parameter-only views MUST NOT include `sql_table_name` and MUST use `parameter:` blocks.
- `deterministic-baseline`: Add scenario — parameter-only datasources produce `sql_table_name: null` in the baseline view dict.

## Impact

- **Code**: 3 files, ~10 lines total.
  - `src/tableau_migrate/agent/baseline.py` — 3-line guard before the view dict return.
  - `src/tableau_migrate/agent/schemas.py` — 1-line field addition to `ViewSchema`.
  - `src/tableau_migrate/agent/prompts.py` — ~6-line rule addition to `GENERATE_SYSTEM_PROMPT`.
- **Tests**: New unit tests in `tests/unit/test_baseline_parameters.py` (baseline guard) and `tests/unit/test_prompt_parameter_rule.py` (prompt content check). New integration test asserting the agent pipeline produces `parameter:` blocks and no `sql_table_name` for the `workbook_with_parameters.twb` fixture.
- **No new dependencies.**
- **No breaking changes** — `ViewSchema` addition is backward-compatible (optional field with default `None`).
