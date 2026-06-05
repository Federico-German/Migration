## 1. RED — State Schema Tests

- [x] 1.1 Add test: `MigrationState` has `decision_log` field with append-only reducer (`tests/unit/test_migration_state.py`)
- [x] 1.2 Add test: `MigrationState` has `unsupported_features` field with append-only reducer (`tests/unit/test_migration_state.py`)
- [x] 1.3 Run tests — must FAIL (fields don't exist yet)

## 2. GREEN — State Schema Implementation

- [x] 2.1 Add `decision_log_reducer` (or reuse `reasoning_log_reducer`) and `decision_log` field to `MigrationState` (`src/tableau_migrate/agent/state.py`)
- [x] 2.2 Add `unsupported_features` field to `MigrationState` with append-only reducer (`src/tableau_migrate/agent/state.py`)
- [x] 2.3 Add `decision_log: []` and `unsupported_features: []` to initial state dicts in `cli.py` (both `analyze` and `migrate` commands)
- [x] 2.4 Run tests from section 1 — all must pass

## 3. RED — Decide Phase Tests

- [x] 3.1 Add test: `run_decide_phase` processes each field into a `DecisionItem` and produces one decision log entry per field (`tests/unit/test_decide_phase.py`)
- [x] 3.2 Add test: unsupported fields produce `UnsupportedFeatureEntry` dicts in returned state (`tests/unit/test_decide_phase.py`)
- [x] 3.3 Add test: low-confidence fields (`< 0.8`) get `human_review_recommended=True` and a warning (`tests/unit/test_decide_phase.py`)
- [x] 3.4 Add test: fields from different views get view-qualified `object_id` (`view_name.field_name`) (`tests/unit/test_decide_phase.py`)
- [x] 3.5 Add test: empty semantic model (no views) produces empty decision log (`tests/unit/test_decide_phase.py`)
- [x] 3.6 Run tests — must FAIL (function doesn't exist yet)

## 4. GREEN — Decide Phase Implementation

- [x] 4.1 Implement `run_decide_phase(state)` in `src/tableau_migrate/agent/phases.py`: instantiate `DecisionEngine`, iterate fields, collect results, return `{"decision_log": [...], "unsupported_features": [...]}` partial state update
- [x] 4.2 Run tests from section 3 — all must pass

## 5. RED — Graph Wiring Tests

- [x] 5.1 Add/update test: graph has `decide` node between `analyze` and `generate` (`tests/unit/test_graph.py`)
- [x] 5.2 Add/update test: `should_stop_after` conditional edge is after `decide`, not after `analyze` (`tests/unit/test_graph.py`)
- [x] 5.3 Add/update test: `stop_after="analyze"` runs ingest → analyze → decide → END (`tests/unit/test_graph.py`)
- [x] 5.4 Run tests — must FAIL (graph still has old topology)

## 6. GREEN — Graph Wiring Implementation

- [x] 6.1 Add `decide` node to `build_graph()` in `src/tableau_migrate/agent/graph.py`
- [x] 6.2 Change edge: `analyze` → `decide` (was `analyze` → conditional)
- [x] 6.3 Move `should_stop_after` conditional edge to after `decide`: `decide` → conditional → `generate` or END
- [x] 6.4 Run tests from section 5 — all must pass

## 7. RED — build_result Tests

- [x] 7.1 Add test: `build_result` populates `decision_log` from `final_state["decision_log"]` (`tests/unit/test_cli.py`)
- [x] 7.2 Add test: `build_result` populates `unsupported_features` from `final_state["unsupported_features"]` (not synthesized from fields) (`tests/unit/test_cli.py`)
- [x] 7.3 Run tests — must FAIL

## 8. GREEN — build_result Implementation

- [x] 8.1 In `build_result` (`src/tableau_migrate/cli.py`), add `decision_log=[MigrationDecisionLogEntry(**e) for e in final_state.get("decision_log", [])]`
- [x] 8.2 Replace the `unsupported_features` list comprehension with `unsupported_features=[UnsupportedFeatureEntry(**e) for e in final_state.get("unsupported_features", [])]`
- [x] 8.3 Run tests from section 7 — all must pass

## 9. REFACTOR — Integration Verification

- [x] 9.1 Update `test_graph_integration.py` to expect the 5-node topology and verify `decision_log` is populated after a full run
- [x] 9.2 Run full test suite — no regressions
- [x] 9.3 Review: no duplicate unsupported-feature logic remains in `build_result`
