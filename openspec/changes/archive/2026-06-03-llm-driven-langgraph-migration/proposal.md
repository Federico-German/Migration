## Why

The current migration pipeline is deterministic-first with LLM as a last-resort fallback for ambiguous cases. This produces structurally correct but semantically shallow output — mechanical snake_case names with no business intent, rigid regex-based classification, no inferred relationships between datasources, and template-based LookML generation that misses context. The LLM is treated as a classification oracle rather than a reasoning engine, and its outputs carry no reasoning chain. The result is a migration that requires heavy manual rework to produce a useful semantic layer.

This change redesigns the core pipeline around a LangGraph agent that uses the LLM to drive semantic understanding, naming, classification, relationship inference, and LookML generation — with full reasoning records for every decision. It also adds Tableau MCP Server integration (via `langchain-mcp-adapters`) as an optional enrichment path that provides dramatically richer metadata than XML parsing alone (explicit join relationships, data categories, aggregation defaults, datasource descriptions). A curated knowledge base of Tableau function semantics and LookML syntax patterns grounds the agent's reasoning in accurate reference material.

## What Changes

- Replace the sequential `workflow/runner.py` loop with a **LangGraph `StateGraph`** organized into phases: `ingest` → `analyze` → `generate` → `validate`, with a conditional feedback loop from validate back to generate.
- The **analyze phase** (LLM-driven) replaces `semantic/normalize.py`, `semantic/graph.py`, `classification/rules.py`, and `calculations/translator.py`. The LLM produces an enriched semantic model with business-intent naming, field classification with reasoning, inferred relationships, and risk assessments.
- The **generate phase** (LLM-driven) replaces `lookml/renderer.py`. The LLM generates LookML directly using full workbook context, not templates.
- The **validate phase** (hybrid) keeps deterministic checks and adds LLM self-review. Validation failures can loop back to generation with feedback.
- Add **Tableau MCP Server integration** via `langchain-mcp-adapters` as an optional input mode. Three input modes: offline (`.twb`/`.twbx` only), live (Tableau Server/Cloud via MCP), or both (richest).
- Add a **curated knowledge base** (~15-20 markdown files) covering Tableau function semantics, LookML syntax/patterns, and migration-specific mappings. Exposed as `search_tableau_docs` and `search_lookml_docs` agent tools with keyword search (swappable to embeddings later).
- Introduce **reasoning records** for every LLM decision: reasoning chain, alternatives considered, confidence, and model metadata.
- Replace the `DecisionEngine` pause/resume mechanism with LangGraph's `interrupt_before` for human-in-the-loop.
- Add `langgraph`, `langchain-openai`, and `langchain-mcp-adapters` as dependencies.
- Keep ingestion/parsing, file I/O, and deterministic validation checks unchanged.
- **TDD is REQUIRED (non-negotiable)**: Red–Green–Refactor for every behavior. Tests written FIRST (failing), then implementation. Task list explicitly sequences: tests → implementation → refactor.

## Capabilities

### New Capabilities

- `langgraph-agent`: Single LangGraph `StateGraph` agent with phase-based nodes (ingest, analyze, generate, validate), conditional edges for validation feedback loops, tool-calling (ReAct pattern), and `interrupt_before` for human-in-the-loop. Designed for future multi-agent expansion (each phase can become a subgraph).
- `tableau-mcp-integration`: Optional Tableau MCP Server integration via `langchain-mcp-adapters`. Provides access to `get-datasource-metadata`, `query-datasource`, `list-workbooks`, `list-datasources`, and other Tableau MCP tools. Three input modes: offline `.twb`/`.twbx`, live Tableau Server/Cloud, or both.
- `knowledge-base`: Curated markdown reference files for Tableau functions/concepts (~8-10 files) and LookML syntax/patterns (~5-7 files) plus migration-specific mappings (~2-3 files). Exposed as `search_tableau_docs` and `search_lookml_docs` LangGraph tools with keyword-based search. Tool interface is backend-agnostic (swap to embeddings later without changing agent code).
- `semantic-analysis`: LLM-driven semantic analysis phase that replaces mechanical normalization, graph construction, and rule-based classification. Produces an enriched semantic model with business-intent naming, field classification with reasoning chains, inferred cross-datasource relationships, and risk assessments.
- `llm-lookml-generation`: LLM-driven LookML generation that replaces template-based rendering. Uses full workbook context and the enriched semantic model to produce LookML with meaningful names, descriptions, and appropriate type selections, with reasoning for each decision.
- `reasoning-records`: Structured reasoning log that records every LLM decision with: reasoning chain, alternatives considered and why rejected, confidence, object context, output, and model metadata (provider, model, token usage).
- `agent-tools`: Custom Python tools for the LangGraph agent: `read_twb_file`, `write_lookml_file`, `validate_lookml_syntax`, `check_field_references`, `read_semantic_model`, `update_semantic_model`, plus the knowledge base search tools.

### Modified Capabilities

- `workflow-orchestration`: Replace sequential runner with LangGraph StateGraph. State schema changes from Pydantic `WorkflowState` to `TypedDict`-based `MigrationState`. Pause/resume changes from file-based to LangGraph checkpointing with `interrupt_before`.
- `llm-provider`: Evolve from direct OpenAI SDK wrapper to LangChain `ChatModel` integration (`langchain-openai`). Provider abstraction remains but the interface shifts to support tool-calling and structured output.

## Impact

- **Dependencies added**: `langgraph>=0.4`, `langchain-openai>=0.3`, `langchain-mcp-adapters>=0.1`. Tableau MCP server requires Node.js (`npx`) on the host for live mode — this is an optional runtime dependency.
- **Modules replaced**: `workflow/runner.py`, `workflow/nodes.py`, `workflow/state.py` → new `agent/` module. `semantic/normalize.py`, `semantic/graph.py` → absorbed into analyze phase. `classification/rules.py`, `calculations/translator.py` → absorbed into analyze phase. `lookml/renderer.py` → absorbed into generate phase. `decisions/engine.py` → replaced by LangGraph `interrupt_before`.
- **Modules kept**: `ingestion/loader.py`, `tableau_parser/`, `inventory/extractor.py`, `inventory/models.py`, `lookml/writer.py`, `reporting/writers.py`, `validation/` (checks stay, runner wraps), `cli.py` (updated for new modes), `config.py` (extended for Tableau MCP + LangGraph settings).
- **New module**: `src/tableau_migrate/agent/` (graph builder, state, tools, prompts). `src/tableau_migrate/knowledge/` (curated markdown files + search tools).
- **CLI changes**: New flags for input mode (`--server`, `--site`, `--pat-name`, `--pat-value` for live/both modes).
- **Environment variables**: `TABLEAU_SERVER`, `TABLEAU_SITE_NAME`, `TABLEAU_PAT_NAME`, `TABLEAU_PAT_VALUE` (optional, only for live/both modes). Existing `OPENAI_API_KEY` remains required for LLM features.
- **Testing**: All existing tests remain valid for kept modules. New tests required for agent graph, tools, knowledge base search, MCP integration, reasoning records, and phase behaviors. TDD enforced: RED → GREEN → REFACTOR for every behavior.
