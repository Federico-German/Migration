## Context

The LangGraph pipeline currently has 4 nodes: `ingest → analyze → generate → validate`. The `DecisionEngine` class in `decisions/engine.py` is fully implemented and tested but never called. The analyze phase produces a `semantic_model` with per-field classification (lookml_type, confidence, reason) that maps directly to `DecisionItem`.

## Goals / Non-Goals

**Goals:**

- Wire `DecisionEngine` into the pipeline as a `decide` node between `analyze` and `generate`.
- Populate the `decision_log` field in graph state so `decision_log.md` renders real entries.
- Make the decide node the single source of truth for unsupported feature entries.
- Run the decide node even in analyze-only mode (it's deterministic and fast).

**Non-Goals:**

- Changing `DecisionEngine` internals — they already work.
- Wiring assisted-mode `interrupt_before` for decide (future work).
- Adding LLM provider/model metadata to decision log entries (requires passing LLM config through; separate concern).

## Architecture

```
ingest ──▶ analyze ──▶ decide ──▶ generate ──▶ validate
                         │              ▲          │
                         │              └──────────┘
                         │           (refinement loop)
                         │
                    should_stop_after
                    routes to END when
                    stop_after="analyze"
```

The `should_stop_after` conditional edge moves from after `analyze` to after `decide`. This way, analyze-only runs still get a populated decision log.

## Decisions

### D1: Per-field granularity

**Decision:** Each classified field in `semantic_model.views[*].fields` becomes one `DecisionItem` passed through `DecisionEngine.process()`.

**Rationale:** The decision log report renders per-field entries. Per-view granularity would lose the detail that makes the log useful — individual field confidence, reason, and classification.

**Alternatives considered:**
- *Per-view*: Simpler but loses per-field audit trail. The `MigrationDecisionLogEntry` schema has `object_id` and `original_name` which map to fields, not views.

### D2: Decide node does not filter the semantic model

**Decision:** The decide node logs decisions but does not remove fields from `semantic_model`. Generate already skips `unsupported` fields.

**Rationale:** Keeping the semantic model intact preserves the full picture for downstream reporting. Filtering would require careful coordination and could break generate's assumption about field presence.

### D3: Decide node is canonical source for unsupported features

**Decision:** Remove the `unsupported_features` synthesis from `build_result` in `cli.py`. Instead, `build_result` reads `state["unsupported_features"]` populated by the decide node via `DecisionResult.unsupported_feature_entry`.

**Rationale:** The `DecisionEngine` already produces `UnsupportedFeatureEntry` objects for unsupported/needs_human_review items (lines 141-150 of `engine.py`). Having two sources (decide node + build_result) creates duplication risk.

### D4: DecisionEngine instantiation via state config

**Decision:** The decide node creates `DecisionEngine(mode=state["mode"], confidence_threshold=...)` using the mode from state. The confidence threshold defaults to 0.8 (matching the existing default) and can be overridden via `state["config"]["confidence_threshold"]`.

**Rationale:** Follows the existing dependency injection pattern (`state["config"]["llm"]`). Makes the threshold configurable without changing the engine.

## Data Flow

```
semantic_model.views[*].fields
        │
        ▼
┌─────────────────────────────────────┐
│         run_decide_phase            │
│                                     │
│  engine = DecisionEngine(           │
│    mode=state["mode"],              │
│    confidence_threshold=...         │
│  )                                  │
│                                     │
│  for view in views:                 │
│    for field in view.fields:        │
│      item = DecisionItem(           │
│        object_id=field["name"],     │
│        object_name=                 │
│          field["original_name"],    │
│        object_type="field",         │
│        category=                    │
│          field["lookml_type"],      │
│        confidence=                  │
│          field["confidence"],       │
│        reason=field.get(            │
│          "formula","classified"),   │
│      )                              │
│      result = engine.process(item)  │
│                                     │
│      if result.decision_log_entry:  │
│        → append to decision_log     │
│      if result.unsupported_*:       │
│        → append to unsupported      │
│      if result.warning:             │
│        → append to warnings         │
│                                     │
│  return {                           │
│    "decision_log": [...],           │
│    "unsupported_features": [...],   │
│    "warnings": {"decide": [...]},   │
│  }                                  │
└─────────────────────────────────────┘
```

## State Changes

Add to `MigrationState`:

```python
# Decision output
decision_log: Annotated[list[dict[str, Any]], decision_log_reducer]
unsupported_features: Annotated[list[dict[str, Any]], decision_log_reducer]
```

Both use append-only reducers (same pattern as `reasoning_log`).

## `build_result` Changes

```python
# Extract decision log entries from state
decision_log=[
    MigrationDecisionLogEntry(**entry)
    for entry in final_state.get("decision_log", [])
],
# Extract unsupported features from state (replaces synthesis)
unsupported_features=[
    UnsupportedFeatureEntry(**entry)
    for entry in final_state.get("unsupported_features", [])
],
```

Remove the existing per-field `unsupported_features` list comprehension from `build_result`.

## Risks / Trade-offs

- **Assisted mode not yet wired**: The decide node creates the engine with `mode=state["mode"]`, so if someone passes `--mode assisted`, the engine will pause — but `interrupt_before` isn't configured for the decide node yet. Mitigation: the CLI validates mode and currently only runs auto. Assisted-mode interrupt wiring is future work.
- **Field identity**: `DecisionItem.object_id` uses the normalized field name. If two views have fields with the same name, log entries could be ambiguous. Mitigation: prefix with view name (`view_name.field_name`) for uniqueness.
