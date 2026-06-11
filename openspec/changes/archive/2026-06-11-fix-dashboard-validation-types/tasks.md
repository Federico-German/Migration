## 1. Fix Type Mappings in Dashboard Renderer

- [x] 1.1 Update tests in `tests/unit/test_dashboard_renderer.py`: change `test_text_maps_to_looker_single_value` to assert `single_value`, `test_map_maps_to_looker_geo` to assert `looker_map`, `test_polygon_maps_to_looker_geo` to assert `looker_map`, fallback tests to assert `looker_column`
- [x] 1.2 Fix `_MARK_TYPE_MAP` in `src/tableau_migrate/lookml/dashboard.py`: `"text" → "single_value"`, `"map" → "looker_map"`, `"polygon" → "looker_map"`. Change `_FALLBACK_VIZ_TYPE` to `"looker_column"`
- [x] 1.3 Run `pytest tests/unit/test_dashboard_renderer.py -x` to confirm all mapping tests pass

## 2. Fix Validator Known Types

- [x] 2.1 Add test in `tests/unit/test_agent_tools.py`: `validate_lookml_syntax` with dashboard content containing `type: looker_bar` returns `valid=True`; content with `type: single_value` returns `valid=True`; content with `type: looker_invalid_viz` returns `valid=False`
- [x] 2.2 Expand `known_types` set in `src/tableau_migrate/agent/tools.py` `validate_lookml_syntax` to include dashboard visualization types: `looker_column`, `looker_bar`, `looker_line`, `looker_area`, `looker_pie`, `looker_scatter`, `looker_grid`, `looker_map`, `looker_geo_choropleth`, `looker_funnel`, `looker_waterfall`, `looker_boxplot`, `looker_timeline`, `looker_single_record`, `looker_google_map`, `single_value`, `text`, `button`, `table`
- [x] 2.3 Run `pytest tests/unit/test_agent_tools.py -x` to confirm validator tests pass

## 3. Update Dashboard Enrichment Prompt

- [x] 3.1 Update `DASHBOARD_ENRICH_SYSTEM_PROMPT` example in `src/tableau_migrate/agent/prompts.py`: change `type: looker_bar` to `type: looker_column` in the example block
- [x] 3.2 Remove `type` from the "do not change" list in the prompt rules (keep `name`, `model`, `explore`, `fields`)
- [x] 3.3 Run `pytest tests/unit/test_dashboard_generate_phase.py -x` to confirm no regressions

## 4. Skip Dashboard Re-enrichment on Retry

- [x] 4.1 Add test in `tests/unit/test_dashboard_generate_phase.py`: when `refinement_count > 0` and dashboard artifacts exist in state, `run_generate_phase` does not invoke the LLM enrichment loop for dashboards and preserves existing dashboard artifacts
- [x] 4.2 Implement in `src/tableau_migrate/agent/phases.py`: in the dashboard generation section of `run_generate_phase`, check `refinement_count > 0` and skip `render_dashboard()` + ReAct loop when `.dashboard.lkml` keys already exist in `artifacts`
- [x] 4.3 Run `pytest tests/unit/test_dashboard_generate_phase.py -x` to confirm skip-retry tests pass

## 5. Full Verification

- [x] 5.1 Run `pytest tests/unit/ -x` to confirm no regressions across entire unit test suite

## 6. Follow-up: Dashboard Filter Types (discovered in stress test)

- [x] 6.1 Add `date_filter`, `field_filter`, `string_filter`, `number_filter` to `known_types` in `src/tableau_migrate/agent/tools.py` — LLM-generated dashboard filter blocks use `type: date_filter` which is valid Looker LookML but was being flagged as unknown
- [x] 6.2 Add regression tests in `tests/unit/test_agent_tools.py` for `date_filter` and `field_filter` in dashboard filter blocks
