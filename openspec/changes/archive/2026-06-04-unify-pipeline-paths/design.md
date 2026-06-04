## Context

The system has two code paths for processing Tableau workbooks:

1. **CLI analyze** (`cli.py:analyze`) calls `load_workbook` → `extract_inventory` → `normalize_inventory` → `build_graph` directly, writes 3 JSON files, and exits. It never touches the LangGraph agent or `write_run_artifacts`.

2. **CLI migrate** (`cli.py:migrate`) invokes the LangGraph graph (`ingest → analyze → generate → validate`). The agent's ingest phase calls `read_twb_file` (same underlying `load_workbook` + `extract_inventory`), but **skips normalization and semantic graph building**. `build_deterministic_baseline` re-derives normalization internally from raw dicts. `write_run_artifacts` is never called, so the 8 required report artifacts are never produced.

Additionally, `agent/tools.py` still contains a global `_semantic_model_store` dict and non-closure `read_semantic_model`/`update_semantic_model` functions that were superseded by the closure-based tools in `agent/mcp.py` but never removed.

## Goals / Non-Goals

**Goals:**

- **Single pipeline**: Both `cli analyze` and `cli migrate` use the same LangGraph graph as the execution engine.
- **Ingest produces normalized output**: The ingest phase calls `normalize_inventory()` and `build_graph()` (semantic), storing results in state.
- **Artifacts are always written**: `write_run_artifacts()` is called after every successful run, satisfying the `migration-reporting` spec.
- **Baseline consumes normalized data**: `build_deterministic_baseline` receives `NormalizedDatasource` objects instead of raw dicts, eliminating redundant re-normalization.
- **Dead code removed**: Global `_semantic_model_store` and stale tool functions deleted.
- **Tests reflect reality**: E2E and CLI tests assert on the actual artifact set, not loose exit codes.

**Non-Goals:**

- Changing the EnrichedSemanticModel schema (FieldSchema stays at 17 fields).
- Modifying the ReAct loop, LLM prompts, or description enrichment logic.
- Adding new CLI subcommands or flags.
- Changing the LangGraph node count (no new "report" node — artifact writing stays in CLI layer).

## Decisions

### Decision 1: `cli analyze` delegates to the agent graph (stop after analyze)

**Choice**: `cli analyze` constructs the same LangGraph graph and invokes it with a state flag (`phases=["ingest", "analyze"]` or equivalent early-stop mechanism) so only ingest and analyze run.

**Alternatives considered**:
- *Kill `cli analyze` entirely*: Rejected — it's a documented CLI subcommand in the `cli` spec and useful for inspection without LookML generation.
- *Have analyze call phase functions directly* (`run_ingest_phase` + `run_analyze_phase`): Viable but loses LangGraph's state management and reducer semantics. Choosing graph invocation keeps one code path.

**Mechanism**: Use a `stop_after` key in `state["config"]` that the `should_continue` conditional edge checks. When set, the graph routes to END after the last requested phase instead of continuing. This avoids modifying LangGraph's `interrupt_before` (which is reserved for human-in-the-loop).

### Decision 2: Ingest phase gains normalization + semantic graph

**Choice**: `run_ingest_phase` calls `normalize_inventory(inventory)` and `build_graph(normalized)` (the semantic graph module) after extracting the raw inventory, returning `normalized_model` (serialized JSON) and `semantic_graph_json` in the state update.

**Rationale**: Normalization and graph-building are deterministic, side-effect-free, and logically part of ingestion (they process raw extraction output, no LLM needed). Keeping them in ingest means analyze receives clean, normalized input.

**State additions**:
- `normalized_model: str` — JSON serialization of `NormalizedWorkbook`
- `semantic_graph_json: str` — JSON serialization of `SemanticGraph`

### Decision 3: Baseline accepts `NormalizedDatasource` instead of raw dict

**Choice**: Change `build_deterministic_baseline(ds_dict: dict)` to `build_deterministic_baseline(ds: NormalizedDatasource)`.

**Rationale**: `baseline.py` currently calls `_rehydrate_datasource(ds_dict)` to get a `DatasourceInventory`, then calls `normalize_identifier` and `resolve_collisions` on each field — duplicating work that `normalize_inventory` already did. By accepting the already-normalized datasource, we eliminate redundant normalization and get stable IDs for free.

**Impact**: `run_analyze_phase` deserializes `normalized_model` from state, iterates `normalized.datasources`, and passes each `NormalizedDatasource` to the baseline builder.

### Decision 4: Artifact writing stays in CLI layer, not in the graph

**Choice**: `cli.py` calls `write_run_artifacts(build_result(final_state))` after `graph.invoke` returns.

**Alternatives considered**:
- *Add a 5th "report" node to the graph*: Rejected — artifact writing is I/O, not a state transform. Adding a node just for side effects muddies the graph's pure-function design.
- *Call it inside `run_validate_phase`*: Rejected — validate may loop back to generate; writing artifacts mid-loop is wrong.

**`build_result` helper**: A new function in `reporting/writers.py` (or `cli.py`) that constructs a `MigrationRunResult` from `final_state`, mapping `semantic_model` → field mappings, `reasoning_log` → decision log, etc.

### Decision 5: `cli analyze` writes the analysis artifact subset

`cli analyze` calls `write_run_artifacts` with a `MigrationRunResult` populated from ingest + analyze output. Fields that only exist after generate/validate (e.g., LookML files, validation report) are empty/placeholder. The 3 JSON intermediates (`inventory.json`, `normalized_semantic_model.json`, `semantic_graph.json`) are always written.

### Decision 6: Remove global `_semantic_model_store` and stale functions

The global store in `agent/tools.py` and the non-closure `read_semantic_model()` / `update_semantic_model()` functions are dead code (superseded by closure-based tools in `agent/mcp.py`). They are deleted.

## Risks / Trade-offs

- **`cli analyze` now requires LangGraph in the import path** → Previously analyze only imported ingestion/semantic modules. Now it imports the agent graph. Mitigation: LangGraph is already a project dependency; no new deps needed.
- **`build_deterministic_baseline` signature change is breaking** → All callers (phases.py, tests) must update. Mitigation: There are only ~3 call sites; change is mechanical.
- **`stop_after` mechanism adds conditional edge complexity** → Mitigation: Single check in one conditional edge function; well-tested.
- **`MigrationRunResult` construction from agent state may be incomplete** → The agent's `semantic_model` uses `EnrichedSemanticModel` format while `MigrationRunResult` expects `field_mappings`, `decision_log`, etc. Mitigation: The `build_result` adapter function handles the mapping explicitly; gaps are caught by existing validation checks.

## Open Questions

- Should `cli analyze` emit report markdown files (decision_log, warnings, etc.) or only the 3 JSON intermediates? The current `cli` spec only mentions the JSON files. Proposal: write them anyway (they'll be mostly empty stubs) so validation passes uniformly.
