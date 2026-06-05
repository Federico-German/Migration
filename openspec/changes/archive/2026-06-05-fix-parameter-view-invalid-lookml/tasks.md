## 1. RED — Regression Tests (must fail before any implementation)

- [x] 1.1 Add test in `tests/unit/test_baseline_parameters.py`:
  `test_parameter_only_datasource_has_no_sql_table_name` — build a `NormalizedDatasource`
  with only `is_parameter=True` fields (no `table_name`, no `db_schema`), call
  `build_deterministic_baseline()`, assert `result["views"][0]["sql_table_name"]` is `None`.

- [x] 1.2 Add test in `tests/unit/test_baseline_parameters.py`:
  `test_mixed_datasource_still_has_sql_table_name` — build a `NormalizedDatasource`
  with at least one non-parameter field and `table_name="orders"`, call
  `build_deterministic_baseline()`, assert `sql_table_name == "orders"` (guard must not
  fire for mixed datasources).

- [x] 1.3 Add test in `tests/unit/test_baseline_parameters.py`:
  `test_view_schema_accepts_sql_table_name_none` — construct `ViewSchema(name="parameters",
  source_datasource="Parameters", fields=[], sql_table_name=None)`, assert it validates
  without error. Confirms the schema field exists.

- [x] 1.4 Add test in `tests/unit/test_baseline_parameters.py`:
  `test_view_schema_accepts_sql_table_name_value` — construct `ViewSchema` with
  `sql_table_name="public.orders"`, assert it round-trips through `.model_dump()` correctly.

- [x] 1.5 Add test in `tests/unit/test_prompt_parameter_rule.py`:
  `test_generate_prompt_contains_parameter_only_rule` — assert
  `GENERATE_SYSTEM_PROMPT` contains the string `"is_parameter"` and `"sql_table_name"`
  and `"parameter:"` in the context of a rule (not just the template example).

- [x] 1.6 Add integration test in `tests/unit/test_baseline_parameters.py`:
  `test_baseline_parameters_fixture_end_to_end` — load `workbook_with_parameters.twb`,
  run `parse_file → extract_inventory → normalize_inventory`, find the `Parameters`
  datasource, call `build_deterministic_baseline()`, assert
  `result["views"][0]["sql_table_name"]` is `None`.

- [x] 1.7 Run all new tests — **all must FAIL** (RED phase confirmed before any code change).

## 2. GREEN — Implementation

- [x] 2.1 **`src/tableau_migrate/agent/schemas.py`** — Add to `ViewSchema`:
  ```python
  sql_table_name: Optional[str] = None
  ```
  This makes 1.3 and 1.4 pass.

- [x] 2.2 **`src/tableau_migrate/agent/baseline.py`** — Add `all_params` guard before the
  view dict is returned in `build_deterministic_baseline()`:
  ```python
  all_params = bool(ds.fields) and all(f.is_parameter for f in ds.fields)
  if all_params:
      sql_table_name = None
  ```
  Replace the existing `sql_table_name = view_name` fallback with this guard so the
  existing `if ds.db_schema / elif ds.table_name / else` block feeds into it.
  This makes 1.1, 1.2, and 1.6 pass.

- [x] 2.3 **`src/tableau_migrate/agent/prompts.py`** — Add a `## Parameter-only views`
  section to `GENERATE_SYSTEM_PROMPT` with the rule: when all fields have
  `is_parameter: true`, omit `sql_table_name` and render only `parameter:` blocks.
  Include a minimal correct example. This makes 1.5 pass.

- [x] 2.4 Run all new tests from section 1 — **all must pass** (GREEN phase confirmed).

## 3. REFACTOR — Cleanup and Verification

- [x] 3.1 Update the spec for `llm-lookml-generation`
  (`openspec/specs/llm-lookml-generation/spec.md`) — add scenario:
  "Parameter-only view omits sql_table_name and uses parameter blocks".

- [x] 3.2 Update the spec for `deterministic-baseline`
  (`openspec/specs/deterministic-baseline/spec.md`) — add scenario:
  "Parameter-only datasource produces sql_table_name: null in baseline view dict".

- [x] 3.3 Run the full test suite — no regressions.
  ```
  pytest tests/unit/ tests/integration/ -x -q
  ```
