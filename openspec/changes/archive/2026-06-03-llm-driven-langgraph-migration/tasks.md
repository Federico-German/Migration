## 1. Dependencies and Project Setup

- [x] 1.1 Add `langgraph`, `langchain-openai`, `langchain-mcp-adapters` to `pyproject.toml` dependencies
- [x] 1.2 Create `src/tableau_migrate/agent/` module with `__init__.py`
- [x] 1.3 Create `src/tableau_migrate/knowledge/` module with `__init__.py`
- [x] 1.4 Create `src/tableau_migrate/knowledge/tableau/` and `src/tableau_migrate/knowledge/lookml/` and `src/tableau_migrate/knowledge/migration/` directories

## 2. Knowledge Base — Tableau Reference Files (Content)

- [x] 2.1 Write `knowledge/tableau/functions/aggregation_functions.md` — SUM, AVG, COUNT, COUNT_DISTINCT, MIN, MAX with syntax, semantics, LookML mapping, migration notes
- [x] 2.2 Write `knowledge/tableau/functions/table_calculation_functions.md` — RUNNING_TOTAL, RUNNING_SUM, WINDOW_SUM, WINDOW_AVG, RANK, INDEX, FIRST, LAST, LOOKUP with syntax, semantics, UNSUPPORTED status, and explanation of viz-level dependency
- [x] 2.3 Write `knowledge/tableau/functions/lod_expressions.md` — FIXED, INCLUDE, EXCLUDE with syntax, semantics, migration risk (HIGH), derived table approach, examples
- [x] 2.4 Write `knowledge/tableau/functions/string_functions.md` — LEFT, RIGHT, MID, CONTAINS, REPLACE, UPPER, LOWER, TRIM, LEN, SPLIT with SQL equivalents
- [x] 2.5 Write `knowledge/tableau/functions/date_functions.md` — DATETRUNC, DATEDIFF, DATEADD, DATEPART, TODAY, NOW, YEAR, MONTH, DAY with SQL and LookML dimension_group mappings
- [x] 2.6 Write `knowledge/tableau/functions/logical_functions.md` — IF/THEN/ELSE, CASE/WHEN, IIF, ZN, IFNULL, ISNULL with SQL CASE WHEN mappings
- [x] 2.7 Write `knowledge/tableau/functions/type_conversion_functions.md` — INT, FLOAT, STR, DATE, DATETIME with SQL CAST mappings
- [x] 2.8 Write `knowledge/tableau/concepts/tableau_specific_behavior.md` — addressing, partitioning, compute using, marks card context, aggregation vs. row-level, data blending caveats
- [x] 2.9 Write `knowledge/tableau/concepts/data_types.md` — Tableau type system (STRING, INTEGER, REAL, DATE, DATETIME, BOOLEAN) with LookML type equivalents

## 3. Knowledge Base — LookML Reference Files (Content)

- [x] 3.1 Write `knowledge/lookml/syntax/dimensions.md` — dimension syntax, all parameters (type, sql, label, description, hidden, primary_key, etc.), type options (string, number, yesno, tier, zipcode), examples
- [x] 3.2 Write `knowledge/lookml/syntax/measures.md` — measure syntax, all types (sum, count, count_distinct, average, number, min, max, list, etc.), sql parameter, filters parameter, drill_fields, examples
- [x] 3.3 Write `knowledge/lookml/syntax/dimension_groups.md` — dimension_group syntax, type: time, timeframes, convert_tz, datatype options, type: duration, examples
- [x] 3.4 Write `knowledge/lookml/syntax/derived_tables.md` — sql-based vs native derived tables, materialization, sql_trigger_value, distribution/sortkeys, examples
- [x] 3.5 Write `knowledge/lookml/syntax/explores_and_joins.md` — explore syntax, join syntax, relationship types (many_to_one, one_to_many, etc.), sql_on, type (left_outer, inner, etc.), examples
- [x] 3.6 Write `knowledge/lookml/patterns/naming_conventions.md` — LookML naming best practices, view naming, field naming, label conventions
- [x] 3.7 Write `knowledge/lookml/patterns/common_patterns.md` — aggregate ratio measures, yesno flags, case-based dimensions, date handling, percent-of-total, filtered measures

## 4. Knowledge Base — Migration Reference Files (Content)

- [x] 4.1 Write `knowledge/migration/tableau_to_lookml_type_map.md` — comprehensive mapping of Tableau datatypes/roles to LookML dimension/measure types with decision criteria
- [x] 4.2 Write `knowledge/migration/common_pitfalls.md` — fanout risks, aggregation changes, LOD → derived table complexity, table calc impossibility, parameter migration limitations, null handling differences
- [x] 4.3 Write `knowledge/migration/unsupported_patterns.md` — definitive list of Tableau patterns that cannot be migrated to LookML with explanation of why each is unsupported

## 5. Knowledge Base — Search Tools (RED → GREEN → REFACTOR)

- [x] 5.1 Write tests for `search_tableau_docs` tool: query matches function name, query matches concept, no-match returns helpful message
- [x] 5.2 Write tests for `search_lookml_docs` tool: query matches LookML syntax, query matches migration pattern
- [x] 5.3 Write test verifying tool interface is backend-agnostic (same signature regardless of search implementation)
- [x] 5.4 Implement `search_tableau_docs` tool with keyword-based search over Tableau markdown files
- [x] 5.5 Implement `search_lookml_docs` tool with keyword-based search over LookML and migration markdown files
- [x] 5.6 Refactor search implementation if needed for clarity

## 6. MigrationState Schema (RED → GREEN → REFACTOR)

- [x] 6.1 Write tests for `MigrationState` TypedDict: verify all required fields exist, reasoning_log uses list append reducer, messages uses list append reducer
- [x] 6.2 Implement `MigrationState` TypedDict in `src/tableau_migrate/agent/state.py`
- [x] 6.3 Refactor state module if needed

## 7. Agent Tools — Ingestion and Output (RED → GREEN → REFACTOR)

- [x] 7.1 Write tests for `read_twb_file` tool: parse .twb, parse .twbx, invalid file returns error
- [x] 7.2 Write tests for `write_lookml_file` tool: write view file, parent directories created
- [x] 7.3 Write tests for `validate_lookml_syntax` tool: valid LookML passes, invalid LookML fails with details
- [x] 7.4 Write tests for `check_field_references` tool: all references valid, unresolved reference detected
- [x] 7.5 Write tests for `read_semantic_model` and `update_semantic_model` tools
- [x] 7.6 Implement `read_twb_file` tool wrapping existing `load_workbook()` + `extract_inventory()`
- [x] 7.7 Implement `write_lookml_file` tool
- [x] 7.8 Implement `validate_lookml_syntax` tool
- [x] 7.9 Implement `check_field_references` tool
- [x] 7.10 Implement `read_semantic_model` and `update_semantic_model` tools
- [x] 7.11 Refactor tools module for consistency

## 8. Reasoning Records (RED → GREEN → REFACTOR)

- [x] 8.1 Write tests for reasoning record structure: all required fields, reasoning chain is ordered list, alternatives documented
- [x] 8.2 Write tests for append-only behavior: records accumulate across phases, records never overwritten on retry
- [x] 8.3 Write tests for token usage tracking in reasoning records
- [x] 8.4 Write tests for reasoning log persistence: serialized to JSON, no secrets in output
- [x] 8.5 Implement reasoning record schema/helper in `src/tableau_migrate/agent/reasoning.py`
- [x] 8.6 Implement reasoning log serialization
- [x] 8.7 Refactor reasoning module if needed

## 9. LLM Provider Migration (RED → GREEN → REFACTOR)

- [x] 9.1 Write tests for ChatOpenAI integration: model uses temperature=0 by default, tool-calling via bind_tools
- [x] 9.2 Write tests for API key from environment: missing key raises error, key never in outputs
- [x] 9.3 Write tests for sensitive metadata redaction in LLM context
- [x] 9.4 Write tests for malformed output fallback: unparseable response → needs_human_review
- [x] 9.5 Write tests for retry exhaustion: 3 failures → warning + needs_human_review
- [x] 9.6 Implement LangChain ChatModel setup in `src/tableau_migrate/agent/llm.py` (wrapping `langchain-openai`)
- [x] 9.7 Implement retry and fallback logic
- [x] 9.8 Refactor provider module if needed

## 10. System Prompts (RED → GREEN → REFACTOR)

- [x] 10.1 Write tests for system prompts: each phase has a non-empty prompt, prompts contain required role keywords (e.g., analyze prompt contains "semantic", generate prompt contains "LookML"), prompts do not contain secrets
- [x] 10.2 Write system prompt for `ingest` phase: load Tableau workbook, produce raw inventory
- [x] 10.3 Write system prompt for `analyze` phase: semantic layer architect role, field classification with reasoning, relationship inference, risk assessment, business-intent naming
- [x] 10.4 Write system prompt for `generate` phase: LookML developer role, context-aware generation, descriptions, reasoning records per object
- [x] 10.5 Write system prompt for `validate` phase: migration reviewer role, syntax checks, semantic consistency
- [x] 10.6 Store prompts in `src/tableau_migrate/agent/prompts.py`
- [x] 10.7 Refactor prompts if needed for clarity

## 11. LangGraph StateGraph — Core Agent (RED → GREEN → REFACTOR)

- [x] 11.1 Write tests for graph construction: four phase nodes exist (ingest, analyze, generate, validate), edges connect them in order
- [x] 11.2 Write tests for ingest phase: calls read_twb_file, populates raw_inventory in state
- [x] 11.3 Write tests for analyze phase: produces semantic_model and reasoning_log entries (mock LLM)
- [x] 11.4 Write tests for generate phase: produces generated_artifacts via write_lookml_file tool (mock LLM)
- [x] 11.5 Write tests for validate phase: checks validation, sets needs_refinement flag on failure
- [x] 11.6 Write tests for validation feedback loop: routes back to generate on failure, bounded to 2 retries, marks needs_human_review after max retries
- [x] 11.7 Implement graph builder in `src/tableau_migrate/agent/graph.py`
- [x] 11.8 Implement phase node functions in `src/tableau_migrate/agent/phases.py`
- [x] 11.9 Wire ToolNode with combined tool set
- [x] 11.10 Refactor agent module for clarity

## 12. Human-in-the-Loop (RED → GREEN → REFACTOR)

- [x] 12.1 Write tests for assisted mode: graph interrupts via interrupt_before on low-confidence decisions
- [x] 12.2 Write tests for auto mode: graph never interrupts
- [x] 12.3 Write tests for resume after human input: graph resumes from checkpoint
- [x] 12.4 Implement interrupt_before configuration for assisted mode
- [x] 12.5 Implement LangGraph checkpointer (MemorySaver for POC)
- [x] 12.6 Refactor HITL logic if needed

## 13. Tableau MCP Integration (RED → GREEN → REFACTOR)

- [x] 13.1 Write tests for MCP client connection: valid credentials start server, missing credentials → offline mode
- [x] 13.2 Write tests for tool set composition: offline mode has only custom tools, live mode has custom + MCP tools
- [x] 13.3 Write tests for three input modes: offline (.twb only), live (MCP only), both (.twb + MCP)
- [x] 13.4 Write tests for rich metadata usage: relationships from MCP → explore joins, data categories → classification confidence
- [x] 13.5 Write tests for query-datasource: successful query returns data, failed query logs warning and continues
- [x] 13.6 Implement MCP client setup in `src/tableau_migrate/agent/mcp.py` using `MultiServerMCPClient`
- [x] 13.7 Implement input mode detection and routing logic
- [x] 13.8 Refactor MCP integration if needed

## 14. Semantic Analysis Phase — LLM-Driven (RED → GREEN → REFACTOR)

- [x] 14.1 Write tests for enriched semantic model output structure: views with business names, fields with classifications, relationships, risk assessments
- [x] 14.2 Write tests for business-intent naming: datasource gets meaningful name, calculated field gets descriptive name, original names preserved
- [x] 14.3 Write tests for field classification with reasoning: reasoning chain present, alternatives documented, confidence scored
- [x] 14.4 Write tests for relationship inference: shared entity detected, MCP relationships used when available, no false relationships
- [x] 14.5 Write tests for risk assessment: table calc → unsupported/high, LOD → high-risk, simple formula → low-risk
- [x] 14.6 Implement analyze phase logic (LLM-driven with structured output)
- [x] 14.7 Refactor analyze phase if needed

## 15. LookML Generation Phase — LLM-Driven (RED → GREEN → REFACTOR)

- [x] 15.1 Write tests for LLM-generated LookML: view file with dimensions/measures/descriptions, model file with explores/joins
- [x] 15.2 Write tests for unsupported fields excluded from LookML output
- [x] 15.3 Write tests for context-aware type selection: aggregate ratio → type: number, count_distinct for appropriate fields
- [x] 15.4 Write tests for LookML descriptions from context: calculated fields get meaningful descriptions, traceability to original name
- [x] 15.5 Write tests for reasoning record per generated object
- [x] 15.6 Write tests for write artifacts via tool: LookML written via write_lookml_file, paths recorded in generated_artifacts
- [x] 15.7 Implement generate phase logic (LLM-driven)
- [x] 15.8 Refactor generate phase if needed

## 16. CLI Updates (RED → GREEN → REFACTOR)

- [x] 16.1 Write tests for new CLI flags: --server, --site, --pat-name, --pat-value for live/both modes
- [x] 16.2 Write tests for config validation: MCP credentials, LLM settings, mode selection
- [x] 16.3 Update `cli.py` to support three input modes (offline, live, both)
- [x] 16.4 Update `cli.py` to use the new LangGraph agent instead of the sequential runner
- [x] 16.5 Update `config.py` to include Tableau MCP and LangGraph configuration options
- [x] 16.6 Refactor CLI if needed

## 18. LLM-Driven Phase Implementation (RED → GREEN → REFACTOR)

Implements Decisions 11–16 from the explore session (2026-06-03). Replaces the stubs in `phases.py` with real LLM-driven logic.

### 18.1 EnrichedSemanticModel Schema (`agent/schemas.py`)

- [x] 18.1.1 RED: Write tests for `FieldSchema` — all 17 fields present, `lookml_type` enum validates, `confidence` bounded 0.0–1.0, `measure_type` optional
- [x] 18.1.2 RED: Write tests for `ViewSchema` — `name`, `source_datasource`, `fields` list of `FieldSchema`
- [x] 18.1.3 RED: Write tests for `RelationshipSchema` — `left_view`, `right_view`, `join_field`, `relationship`, `confidence`, `reasoning`
- [x] 18.1.4 RED: Write tests for `EnrichedSemanticModel` — `views` list, `relationships` list, `warnings` list; `.model_dump()` serializes enums as strings
- [x] 18.1.5 GREEN: Implement Pydantic models in `agent/schemas.py`
- [x] 18.1.6 REFACTOR: Clean up schema module if needed

### 18.2 Closure-Based Tool Scoping (replaces global `_semantic_model_store`)

- [x] 18.2.1 RED: Write tests for `_make_semantic_model_tools(store)` — tools write/read from provided store, not global; two invocations with separate stores don't interfere
- [x] 18.2.2 RED: Write tests for `_make_write_tool(artifacts)` — `write_lookml_file` captures path+content in closure dict AND writes to disk
- [x] 18.2.3 RED: Write tests for per-phase tool subsets — analyze tools: `search_tableau_docs`, `search_lookml_docs`, `update_semantic_model`, `read_semantic_model`; generate tools: `write_lookml_file`, `validate_lookml_syntax`, `check_field_references`, `search_lookml_docs`, `read_semantic_model`
- [x] 18.2.4 GREEN: Implement closure-based tool factories in `agent/mcp.py`
- [x] 18.2.5 GREEN: Add `get_analyze_tools(store)` and `get_generate_tools(artifacts)` helpers
- [x] 18.2.6 REFACTOR: Remove global `_semantic_model_store` from `tools.py` if no longer needed

### 18.3 ReAct Loop Engine (`agent/react.py`)

- [x] 18.3.1 RED: Write tests for `_run_react_loop` — mock LLM returns no tool calls → returns final message immediately
- [x] 18.3.2 RED: Write tests for tool execution — mock LLM returns tool call → tool executed → ToolMessage appended → loop continues
- [x] 18.3.3 RED: Write tests for max iterations — loop terminates at `max_iterations`, returns last response even if tool calls pending
- [x] 18.3.4 RED: Write tests for hallucinated tool name — unknown tool → error message in ToolMessage, loop continues
- [x] 18.3.5 RED: Write tests for token usage accumulation — usage summed across all LLM calls in the loop
- [x] 18.3.6 GREEN: Implement `_run_react_loop(llm, tools, system_prompt, user_message, max_iterations)` in `agent/react.py`
- [x] 18.3.7 REFACTOR: Clean up loop module if needed

### 18.4 Analyze Phase — LLM Wiring (replaces stub)

- [x] 18.4.1 RED: Write tests for dependency injection — `state["config"]["llm"]` used when present, `build_chat_model()` fallback when absent
- [x] 18.4.2 RED: Write tests for per-datasource batching — state with 2 datasources → 2 LLM call batches → 2 views in semantic model
- [x] 18.4.3 RED: Write tests for structured output extraction — after ReAct loop, final structured call produces `EnrichedSemanticModel`; result `.model_dump()` populates `semantic_model` in state
- [x] 18.4.4 RED: Write tests for reasoning record creation — each datasource gets at least one `ReasoningRecord` in `reasoning_log` with phase="analyze"
- [x] 18.4.5 RED: Write tests for malformed output fallback — LLM returns unparseable output → `semantic_model` contains `needs_human_review: True`
- [x] 18.4.6 RED: Update existing `test_analyze_phase.py` tests to use mock LLM via `config["llm"]` (remove `_status == "pending_llm_implementation"` escape hatches)
- [x] 18.4.7 GREEN: Implement `run_analyze_phase` in `agent/phases.py` — ReAct loop + structured output + reasoning records
- [x] 18.4.8 REFACTOR: Clean up analyze phase if needed

### 18.5 Generate Phase — LLM Wiring (replaces stub)

- [x] 18.5.1 RED: Write tests for dependency injection — same pattern as analyze
- [x] 18.5.2 RED: Write tests for per-datasource generation — each view in semantic model → LLM call → LookML content written via tool
- [x] 18.5.3 RED: Write tests for artifact collection via closure — `write_lookml_file` calls captured in `generated_artifacts` dict
- [x] 18.5.4 RED: Write tests for unsupported field exclusion — fields with `lookml_type="unsupported"` skipped or commented in output
- [x] 18.5.5 RED: Write tests for refinement feedback — when `state["refinement_feedback"]` is non-empty, it's included in the user message to the LLM
- [x] 18.5.6 RED: Write tests for reasoning records — each generated view gets a `ReasoningRecord` with phase="generate"
- [x] 18.5.7 RED: Update existing `test_generate_phase.py` tests to use mock LLM via `config["llm"]`
- [x] 18.5.8 GREEN: Implement `run_generate_phase` in `agent/phases.py` — ReAct loop + closure-captured artifacts + reasoning records
- [x] 18.5.9 REFACTOR: Clean up generate phase if needed

### 18.6 Integration Verification

- [x] 18.6.1 RED: Write test for full graph traversal with mock LLM — ingest → analyze → generate → validate → all state keys populated
- [x] 18.6.2 RED: Write test for validation feedback loop with mock LLM — validate fails → generate re-runs with feedback → validate passes
- [x] 18.6.3 GREEN: Verify all existing integration tests in `test_agent_e2e.py` pass with mock LLM injection
- [x] 18.6.4 REFACTOR: Remove any dead code or unused stubs

## 17. Integration Tests

- [x] 17.1 Write end-to-end test: offline mode with `simple_workbook.twb` → enriched semantic model → LookML → validation → reasoning log
- [x] 17.2 Write end-to-end test: auto mode runs to completion without interruption
- [x] 17.3 Write end-to-end test: assisted mode interrupts on low-confidence decision (mock LLM)
- [x] 17.4 Write end-to-end test: validation feedback loop triggers regeneration (mock LLM)
- [x] 17.5 Write integration test: MCP tools available when credentials configured, absent when not (mock MCP server)
- [x] 17.6 Write integration test: reasoning log contains records from all phases with no secrets
