## 1. Tests — Helper Functions

- [x] 1.1 **Tests** (`tests/unit/test_derived_table_source_fix.py`): `_resolve_parent_view_name` — finds parent via relationship (`right_view` match returns `left_view`); falls back to `source_datasource` match against non-derived-table views; returns `None` when no match; ignores other derived tables in fallback; relationship takes priority over fallback
- [x] 1.2 **Tests** (`tests/unit/test_derived_table_source_fix.py`): `_fix_derived_table_source` — replaces wrong view name in `${wrong.SQL_TABLE_NAME}`; leaves correct reference unchanged; handles multiline SQL; returns content unchanged when no `SQL_TABLE_NAME` reference present; patches multiple references

## 2. Implement — Helper Functions

- [x] 2.1 **Implement** `_resolve_parent_view_name(view_name, views, relationships)` in `agent/phases.py` — scan relationships for `right_view == view_name`, return `left_view`; fallback: match `source_datasource` against views with non-null `sql_table_name`; return `None` if no match
- [x] 2.2 **Implement** `_fix_derived_table_source(content, parent_view_name)` in `agent/phases.py` — `re.sub(r'\$\{[^}]+\.SQL_TABLE_NAME\}', f'${{{parent_view_name}.SQL_TABLE_NAME}}', content)`

## 3. Tests — Generate Phase Integration

- [x] 3.1 **Tests** (`tests/unit/test_derived_table_source_fix.py`): `run_generate_phase` patches wrong `FROM` clause — mock LLM writes derived table with `${order.SQL_TABLE_NAME}`, assert artifact contains `${edge_case_superstore.SQL_TABLE_NAME}` after the phase runs
- [x] 3.2 **Tests** (`tests/unit/test_derived_table_source_fix.py`): `run_generate_phase` includes parent view name in user message for derived table views — inspect LLM invoke args

## 4. Wire — Generate Phase

- [x] 4.1 **Implement** derived-table post-processing in `run_generate_phase` (`agent/phases.py`): after ReAct loop, if view is a derived table and parent view is resolved, call `_fix_derived_table_source` and overwrite artifact + disk file (same pattern as `_inject_hierarchy_lookml`)
- [x] 4.2 **Implement** parent view hint in user message: when view is a derived table and parent view is resolved, append explicit instruction to the user_msg before the ReAct loop

## 5. Verification

- [x] 5.1 Run full test suite — all existing tests pass, no regressions
- [x] 5.2 Verify with `edge_case_superstore.twbx` — `region_category_total_sales.view.lkml` references `${edge_case_superstore.SQL_TABLE_NAME}`
