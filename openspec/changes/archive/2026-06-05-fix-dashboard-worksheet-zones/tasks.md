## 1. RED — Regression Tests

- [x] 1.1 Add test: Salesforce fixture dashboards contain their worksheets (`salesforce_open_pipeline.twbx` → `Open Pipeline` dashboard must list all 7 worksheets: `Avg Days per Opportunity`, `Breakdown by Stage`, `Manager`, `Open Opportunities by Stage`, `Top 10 Opportunities`, `Total Expected Amount`, `Total Opportunities Closing`)
- [x] 1.2 Add test: synthetic XML with `type-v2` zones — only worksheet-name zones without `type-v2` are matched (filter zones with same name are excluded)
- [x] 1.3 Verify existing `test_worksheet_to_dashboard_usage_edges` still passes (legacy `type='worksheet'` format)
- [x] 1.4 Run new tests — 1.1 and 1.2 must FAIL (red phase confirmed)

## 2. GREEN — Fix Implementation

- [x] 2.1 In `_extract_dashboards()` (`src/tableau_migrate/inventory/extractor.py` lines 208–209), change the zone predicate to: match if `type == "worksheet"` (legacy) OR (`name` is in `ws_by_name` AND `type-v2` is absent)
- [x] 2.2 Run all tests from section 1 — all must pass

## 3. REFACTOR — Cleanup and Verification

- [x] 3.1 Extract the zone-matching logic into a clear helper or inline comment explaining the dual-format predicate
- [x] 3.2 Run full test suite — no regressions
