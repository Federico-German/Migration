## Context

The existing `tableau-migrate` POC has a working deterministic pipeline: ingestion → XML parsing → inventory extraction → normalization → semantic graph → classification → formula translation → decision engine → LookML rendering → reporting → validation. The LLM (OpenAI) is used only as a fallback for ambiguous classification and formula translation, behind a provider abstraction.

This redesign inverts the role of the LLM: instead of being a last-resort fallback, it becomes the primary reasoning engine for semantic understanding, naming, classification, relationship inference, and LookML generation. The existing deterministic ingestion/parsing stays, but everything from normalization onward is replaced by a LangGraph agent that reasons about the full workbook context and produces enriched output with auditable reasoning chains.

The redesign also adds Tableau MCP Server as an optional enrichment path (richer metadata than XML parsing alone) and a curated knowledge base as grounding material for the agent.

Constraints:
- Python 3.12+, single-user, local CLI.
- TDD mandatory: RED → GREEN → REFACTOR for every behavior.
- OpenAI is the only LLM provider for this POC.
- Tableau MCP is optional (requires Tableau Server/Cloud + Node.js).
- The curated knowledge base ships with the package (no external dependencies).

## Goals / Non-Goals

**Goals:**

- LLM-driven semantic layer extraction with full reasoning records for every decision.
- Single LangGraph `StateGraph` agent, phase-based, designed for future multi-agent expansion.
- Three input modes: offline `.twb`/`.twbx`, live Tableau Server/Cloud via MCP, or both.
- Curated knowledge base for Tableau function semantics and LookML syntax patterns, exposed as agent tools.
- Business-intent naming, relationship inference, and contextual LookML generation (not templates).
- Validation feedback loop: validator can reject output and loop back to generation with corrections.
- Human-in-the-loop via LangGraph `interrupt_before` (replaces file-based `DecisionEngine` pause/resume).
- All existing ingestion, parsing, file I/O, and deterministic validation logic reused.

**Non-Goals:**

- Multi-agent architecture (designed for, not implemented in this change).
- Embedding-based vector search for the knowledge base (keyword search for now; interface is backend-agnostic).
- Streaming or real-time UI.
- Full Tableau-to-Looker parity (unchanged from original POC scope).
- `langchain-tableau` integration (using Tableau MCP path instead).
- Cost optimization of LLM calls (evaluate after POC).

## Decisions

### Decision 1: Single LangGraph StateGraph with phase nodes

The agent is one `StateGraph` with four primary nodes: `ingest`, `analyze`, `generate`, `validate`. Each node calls the LLM with a phase-specific system prompt and has access to the full tool set. The LLM uses the ReAct pattern (reason → pick tool → observe → reason again) within each phase.

**Why this scales to multi-agent later:** Each phase node is a function. To promote "analyze" to its own agent, replace it with a LangGraph subgraph — the outer graph's state contract and edges don't change.

**Alternatives considered:**
- *Multi-agent from the start (Supervisor pattern)*: rejected. Adds complexity without proven benefit at POC scale. The phase-based design achieves separation of concerns without inter-agent communication overhead.
- *Single ReAct loop without phases*: rejected. No structure to control reasoning scope — the agent would try to do everything at once.

### Decision 2: TypedDict-based MigrationState

State is a `TypedDict` (LangGraph convention) with clear sections:

```python
class MigrationState(TypedDict):
    # Input
    input_path: str
    output_dir: str
    mode: str  # "auto" | "assisted"
    config: dict

    # Ingestion output (deterministic)
    raw_inventory: dict

    # Analyze output (LLM-driven)
    semantic_model: dict
    reasoning_log: list[dict]  # append-only

    # Generate output (LLM-driven)
    migration_plan: dict
    generated_artifacts: dict  # file_path -> content

    # Validate output
    validation_results: list[dict]
    needs_refinement: bool
    refinement_feedback: str

    # Human-in-the-loop
    pending_human_decisions: list[dict]
    human_responses: list[dict]

    # LangGraph messages
    messages: list
```

**Why TypedDict over Pydantic BaseModel:** LangGraph's `StateGraph` works natively with `TypedDict` and provides built-in reducers (e.g., `operator.add` for list append). Pydantic would require extra adaptation and fights LangGraph's state update semantics.

### Decision 3: Tableau MCP via langchain-mcp-adapters (Path 1)

Integration with Tableau Server/Cloud uses the official Tableau MCP server (`npx tableau-mcp`) as a subprocess, connected via `langchain-mcp-adapters` `MultiServerMCPClient`. This converts all 21 Tableau MCP tools into LangChain-compatible tools that can be added to the LangGraph `ToolNode`.

**Alternatives considered:**
- *langchain-tableau (Path 2)*: rejected. Provides only one high-level Q&A tool; doesn't expose `get-datasource-metadata` directly, which is the most valuable tool for migration (field metadata, relationships, data categories, aggregation defaults). Also requires JWT auth vs. PAT.
- *Direct Tableau REST API calls*: rejected. More code to write and maintain; MCP server already wraps the APIs correctly.

**Runtime requirements:** Node.js must be installed for `npx` to run the MCP server. This is optional — the agent degrades gracefully to offline mode without it.

### Decision 4: Curated knowledge base with keyword search (Option D)

Reference documentation ships as markdown files under `src/tableau_migrate/knowledge/`:

```
knowledge/
  tableau/
    functions/
      aggregation_functions.md
      table_calculation_functions.md
      lod_expressions.md
      string_functions.md
      date_functions.md
      logical_functions.md
      type_conversion_functions.md
      tableau_specific_behavior.md
    concepts/
      data_types.md
      addressing_partitioning.md
  lookml/
    syntax/
      dimensions.md
      measures.md
      dimension_groups.md
      derived_tables.md
      explores_and_joins.md
    patterns/
      naming_conventions.md
      common_patterns.md
  migration/
    tableau_to_lookml_type_map.md
    common_pitfalls.md
    unsupported_patterns.md
```

Exposed as two agent tools: `search_tableau_docs(query) -> str` and `search_lookml_docs(query) -> str`. Search implementation starts with keyword matching over file headers and content sections. The tool interface is backend-agnostic: swap to embeddings later by changing only the search implementation, not the tool signature.

**Alternatives considered:**
- *Embedding-based RAG with vector store*: deferred. Overkill for ~20 files. The tool interface is designed so this can be added later without changing agent code.
- *Web search / live doc scraping*: rejected. Non-deterministic, slow, requires internet, docs may change between runs.
- *System prompt stuffing*: rejected. Context window waste; not all docs are relevant to every run.

### Decision 5: Reasoning records as append-only log

Every LLM decision appends to `reasoning_log` in state:

```python
{
    "id": "reasoning_001",
    "phase": "analyze",
    "object_id": "field_calculation_123",
    "object_context": {...},
    "decision": "classify_as_calculated_measure",
    "reasoning_chain": [
        "The formula uses SUM() aggregation...",
        "It divides two aggregated fields...",
        "This pattern represents a ratio metric..."
    ],
    "alternatives_considered": [
        {"option": "unsupported", "rejected_because": "..."},
    ],
    "confidence": 0.95,
    "output": {...},
    "model": "gpt-4.1",
    "token_usage": {"prompt": 1250, "completion": 340}
}
```

This replaces the minimal `LLMAuditRecord` model. The key additions are `reasoning_chain` (ordered steps of thought) and `alternatives_considered` (what else was evaluated and why it was rejected).

### Decision 6: Validation feedback loop

The `validate` node checks deterministic constraints (syntax, duplicates, unsupported leak) and optionally runs LLM self-review. On failure, a conditional edge routes back to `generate` with `refinement_feedback` populated. The loop is bounded (max 2 retries) to prevent infinite cycles.

```
generate ──→ validate ──→ done
                │
                └──fail──→ generate (with feedback)
```

**Why:** Template-based generation doesn't need this — it's deterministically correct by construction. LLM generation can produce syntactically or semantically wrong output, so a feedback loop catches mistakes without human intervention.

### Decision 7: Human-in-the-loop via interrupt_before

LangGraph's `interrupt_before` replaces the `DecisionEngine` pause/resume mechanism. When the agent identifies a decision requiring human input (low confidence, unsupported feature, ambiguous classification), the graph interrupts before the relevant node. The user provides input, and the graph resumes from the checkpoint.

**Why over file-based pause/resume:** LangGraph's checkpointing handles state serialization automatically. No manual `workflow_state.json` file. Cleaner resume semantics.

### Decision 8: Tool design for the agent

Tools the agent gets, organized by category:

**Ingestion tools (deterministic):**
- `read_twb_file(path) -> dict` — Parse `.twb`/`.twbx`, return raw inventory
- `tableau_list_datasources()` — [MCP] List available datasources
- `tableau_get_metadata(luid)` — [MCP] Get rich field metadata, relationships
- `tableau_query_data(luid, query)` — [MCP] Execute VizQL query for validation

**Knowledge tools:**
- `search_tableau_docs(query) -> str` — Search curated Tableau reference
- `search_lookml_docs(query) -> str` — Search curated LookML reference

**Output tools (deterministic):**
- `write_lookml_file(path, content)` — Write a .lkml file
- `validate_lookml_syntax(content) -> dict` — Check LookML syntax
- `check_field_references(content) -> dict` — Verify field refs exist

**State tools:**
- `read_semantic_model() -> dict` — Read current enriched model from state
- `update_semantic_model(model)` — Write enriched model to state

MCP tools are only available when Tableau Server credentials are configured. The agent adapts its behavior based on available tools.

### Decision 9: System prompts per phase

Each phase node calls the LLM with a different system prompt that scopes the agent's reasoning:

- **ingest**: "You are loading a Tableau workbook. Use `read_twb_file` for local files, or `tableau_list_datasources` + `tableau_get_metadata` for live server. Produce a raw inventory."
- **analyze**: "You are a semantic layer architect. Given the raw inventory, produce an enriched semantic model with business-intent names, field classifications with reasoning, inferred relationships, and risk assessments. Use `search_tableau_docs` to verify function semantics. For every decision, include your reasoning chain."
- **generate**: "You are a LookML developer. Given the enriched semantic model, generate LookML files. Use `search_lookml_docs` to verify syntax. Use `write_lookml_file` to write output. Include a reasoning record for each generated object."
- **validate**: "You are a migration reviewer. Check the generated LookML against the semantic model. Run `validate_lookml_syntax`. If issues are found, describe what needs to be fixed."

### Decision 10: Dependency stack

```toml
dependencies = [
    "pydantic>=2.0",
    "networkx>=3.0",        # kept for potential graph viz
    "pyyaml>=6.0",
    "typer>=0.12",
    "openai>=1.0",
    "python-dotenv>=1.0",
    "langgraph>=0.4",
    "langchain-openai>=0.3",
    "langchain-mcp-adapters>=0.1",
]
```

Node.js is an optional runtime dependency for Tableau MCP (users who only use offline mode don't need it).

## Risks / Trade-offs

- **Risk: LLM generates syntactically invalid LookML** → Mitigation: `validate_lookml_syntax` tool + validation feedback loop (max 2 retries). Falls back to deterministic template rendering for objects that fail validation twice.
- **Risk: LLM reasoning is inconsistent across runs (non-determinism)** → Mitigation: `temperature: 0` by default. Accept that minor variation may occur; snapshot tests compare structural correctness, not exact string match.
- **Risk: High LLM API cost per workbook migration** → Mitigation: Monitor token usage via reasoning records. Defer optimization to post-POC. Consider caching repeated lookups (e.g., same function reference across fields).
- **Risk: Tableau MCP server requires Node.js** → Mitigation: Tableau MCP is optional. The agent works in offline mode without it. Document the requirement clearly.
- **Risk: Curated knowledge base becomes stale** → Mitigation: Version the markdown files alongside the code. They're small and focused; updating is low-effort. Migration-specific mappings are the most stable content.
- **Risk: Validation feedback loop causes infinite retries** → Mitigation: Hard cap at 2 retries. After that, the object is marked `needs_human_review` and excluded from valid LookML.
- **Risk: Agent tool-calling overhead (many round-trips)** → Mitigation: System prompts guide the agent to batch related lookups. Monitor call counts via reasoning records.
- **Trade-off: Replacing working deterministic code with LLM-driven code** → Accepted. The deterministic code stays available as fallback for validation; the LLM provides richer, more contextual output that reduces manual rework.
- **Trade-off: More dependencies (langgraph, langchain-openai, langchain-mcp-adapters)** → Accepted. These are the standard tools for the job and reduce custom infrastructure.
- **Trade-off: TDD on LLM-driven outputs requires structured output schemas** → Accepted. Tests verify output structure and reasoning record presence, not exact LLM text. Mock the LLM for deterministic test paths.

## Migration Plan

This change modifies the existing POC. Incremental approach:

1. Add new dependencies to `pyproject.toml`.
2. Create `src/tableau_migrate/knowledge/` with curated markdown files and search tools.
3. Create `src/tableau_migrate/agent/` with state, tools, prompts, and graph builder — alongside existing `workflow/`.
4. Wire `ingest` node to existing `load_workbook()` + `extract_inventory()`.
5. Build `analyze` node (LLM-driven semantic analysis).
6. Build `generate` node (LLM-driven LookML generation).
7. Build `validate` node (hybrid validation with feedback loop).
8. Add Tableau MCP integration as optional tool source.
9. Update CLI to support new input modes and use the LangGraph agent.
10. Existing `workflow/` module kept temporarily as reference; removed after new agent is validated.

No rollback needed — this is a POC. Git history provides rollback.

## Open Questions

- ~~**Structured output vs. free-form LLM generation**~~: Resolved — see Decision 11.
- **LookML validation depth**: How deep should `validate_lookml_syntax` go? Simple regex checks vs. a proper LookML parser (e.g., `lkml` Python package)?
- **Knowledge base granularity**: One file per Tableau function (very granular, ~50+ files) vs. grouped by category (~15-20 files)? Recommend grouped for POC, split later if search quality suffers.
- **Max validation retries**: 2 is proposed. Should this be configurable?

---

## Decisions Added During Implementation (Explore Session — 2026-06-03)

### Decision 11: Hybrid ReAct + Structured Output for LLM-Driven Phases

Resolves open question "Structured output vs. free-form LLM generation."

The **analyze phase** uses a hybrid approach:
1. A ReAct loop allows the LLM to call knowledge base tools (`search_tableau_docs`, `search_lookml_docs`) for grounding.
2. After the loop, a **structured output call** (`llm.with_structured_output(EnrichedSemanticModel)`) extracts the final semantic model conforming to a Pydantic schema.
3. This gives tool use for enrichment AND schema-guaranteed output.

The **generate phase** uses a ReAct loop with tools (`write_lookml_file`, `validate_lookml_syntax`, `check_field_references`, `search_lookml_docs`) so the LLM can iteratively write, validate, and fix LookML files.

**Alternatives considered:**
- *Pure structured output (no tools)*: rejected. LLM can't look up knowledge base docs for unfamiliar Tableau functions. Prompts become dead letter.
- *Pure ReAct (no structured output)*: rejected for analyze. Output schema not guaranteed — LLM might return free-form text or malformed JSON.
- *LangGraph subgraph per phase*: deferred. More complex, changes graph topology. The function-internal loop achieves the same result and is easier to test. The design supports upgrading to subgraphs later.

### Decision 12: Closure-Based Tool Scoping (No Global Store)

The existing `_semantic_model_store` global dict in `tools.py` is replaced by **closure-scoped stores** created per phase invocation.

```python
def _make_semantic_model_tools(store: dict):
    @tool
    def update_semantic_model(model: dict) -> dict:
        store["model"] = model
        return {"success": True}
    return [update_semantic_model, ...]
```

Each call to `run_analyze_phase` gets its own `store = {}`. No global state, no cross-test pollution, no concurrency issues.

The same pattern applies to `write_lookml_file` in the generate phase: a closure captures a mutable `artifacts: dict[str, str]` that records what was written, feeding directly into `generated_artifacts` in the state update.

**Why not keep the global:** Process-scoped global prevents concurrent migrations, requires test cleanup, creates a redundant intermediary between the LLM tool call and LangGraph state.

### Decision 13: `EnrichedSemanticModel` Pydantic Schema

A new Pydantic schema in `agent/schemas.py` defines the **contract between analyze and generate**:

- `EnrichedSemanticModel` → `views: list[ViewSchema]`, `relationships: list[RelationshipSchema]`
- `ViewSchema` → `name`, `source_datasource`, `fields: list[FieldSchema]`
- `FieldSchema` → 17 fields including `name`, `original_name`, `lookml_type` (enum: dimension|measure|dimension_group|derived_table|unsupported), `measure_type`, `sql`, `label`, `description`, `migration_risk`, `confidence`, `reasoning`, `needs_human_review`, `formula`, `primary_key`, `hidden`, `value_format_name`, `timeframes`
- `RelationshipSchema` → `left_view`, `right_view`, `join_field`, `relationship`, `confidence`, `reasoning`

Inline `confidence` + `reasoning` per field serves the generate phase (skip low-confidence, add comments). Full `ReasoningRecord` in `reasoning_log` serves the audit trail.

The `sql` field is produced by the analyze phase (LookML SQL, e.g. `${TABLE}.order_id`), not deferred to generate. Analyze = understand semantics, generate = format output.

### Decision 14: Dependency Injection via `state["config"]`

Phase functions obtain the LLM instance from `state["config"]["llm"]`, falling back to `build_chat_model()` if absent:

```python
llm = state.get("config", {}).get("llm") or build_chat_model()
```

Tests pass a mock LLM via config without needing `OPENAI_API_KEY` or monkeypatching. The `config` dict is already part of `MigrationState`.

### Decision 15: Per-Datasource Batching

Both analyze and generate make **one LLM call per datasource** rather than one call for the entire workbook. This keeps context focused, fits token windows, and maps naturally to LookML views (one datasource → one view file).

### Decision 16: Missing `@tool` Wrappers

`read_semantic_model` and `update_semantic_model` exist as plain functions in `tools.py` but were never wrapped as `@tool` in `mcp.py`. These must be added (via closure-based scoping per Decision 12) so the LLM can use them during the ReAct loop. The prompts already reference them.
