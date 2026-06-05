## Why

The `decision_log.md` report is always empty — it contains only the `# Decision Log` header with zero entries. This is because `DecisionEngine` exists as a fully tested class but is **never invoked** anywhere in the LangGraph pipeline. The `build_result` function in `cli.py` constructs `MigrationRunResult` without populating its `decision_log` field, so it defaults to `[]`.

Meanwhile, the analyze phase already produces per-field classification data (type, confidence, reason) that maps directly to `DecisionItem`. The wiring is simply missing.

## What Changes

- Add a new `decide` graph node between `analyze` and `generate` that runs every classified field through `DecisionEngine.process()`.
- Add a `decision_log` field to `MigrationState` (append-only reducer).
- Wire `build_result` to extract `decision_log` entries from state into `MigrationRunResult`.
- Make the `decide` node the canonical source for `unsupported_features` (remove synthesis from `build_result`).
- The `decide` node runs in both `analyze`-only and full pipeline modes (it's cheap and deterministic).

## Capabilities

### New Capabilities

_(none — this activates existing, unused infrastructure)_

### Modified Capabilities

- `migration-decisions`: The "Maintain an auditable decision log" requirement is now actually fulfilled — every field produces a `MigrationDecisionLogEntry`.
- `workflow-orchestration`: The graph gains a fifth node (`decide`) between `analyze` and `generate`.
- `migration-reporting`: `decision_log.md` is populated with real entries.

## Non-goals

- Changing `DecisionEngine` behavior or API — it already works correctly.
- Adding new decision triggers beyond field classification.
- Implementing assisted-mode `interrupt_before` for the decide node (future work).

## Impact

- **Code**: `agent/state.py` (new field), `agent/phases.py` (new node function), `agent/graph.py` (new node + edges), `cli.py` (`build_result` fix).
- **Tests**: New unit tests for the decide phase; update graph integration tests for 5-node topology.
- **No new dependencies.**
