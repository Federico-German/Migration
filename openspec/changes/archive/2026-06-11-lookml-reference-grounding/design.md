## Context

The generate phase (`run_generate_phase`) and dashboard enrichment loop each invoke an LLM via `_run_react_loop` with a system prompt from `prompts.py` and a user message built in `phases.py`. The LLM can optionally call `search_lookml_docs` to query `knowledge/lookml/` markdown files, but this is keyword-based, truncated to 4k chars, and has zero dashboard coverage.

A comprehensive LookML reference (`lookml-reference.txt`, 2144 lines, 27 sections) has been authored at the repo root. It covers every LookML construct including dashboards (§22, 236 lines), Liquid templating (§15), filter expressions (§23), and best practices (§26) — all topics missing from the current knowledge base.

```
Current flow:
                                                    ┌──────────────────────┐
  prompts.py ──▶ system_prompt (small examples) ──▶ │                      │
                                                    │  _run_react_loop()   │
  phases.py  ──▶ user_message (view/dashboard) ──▶  │                      │
                                                    │  LLM may call        │
  knowledge/ ──▶ search_lookml_docs (on-demand) ──▶ │  search_lookml_docs  │
                 keyword search, 4k truncation      │  (often misses)      │
                                                    └──────────────────────┘

Proposed flow:
                                                    ┌──────────────────────┐
  prompts.py ──▶ system_prompt + FULL reference ──▶ │                      │
                 (~15-20k tokens, always present)   │  _run_react_loop()   │
                                                    │                      │
  phases.py  ──▶ user_message (view/dashboard) ──▶  │  LLM has complete    │
                                                    │  LookML knowledge    │
  knowledge/ ──▶ search_lookml_docs (unchanged) ──▶ │  without tool calls  │
                 + new dashboards.md                └──────────────────────┘
```

## Goals / Non-Goals

**Goals:**
- The LLM always has complete LookML syntax knowledge during the generate and dashboard enrichment phases.
- Dashboard LookML enrichment has access to full dashboard syntax (filters, listen blocks, viz types, layout grid, text/button elements).
- The `search_lookml_docs` tool gains dashboard coverage for any phase that calls it.

**Non-Goals:**
- Token cost optimisation (POC priority is output quality).
- Changing the search algorithm or tool interface.
- Injecting the reference into analyze or validate phases.
- Removing or replacing existing knowledge base files.

## Decisions

### 1. Full injection into system prompt vs. user message

**Decision**: Append the full reference to the **system prompt** in `prompts.py`.

**Alternatives considered**:
- *User message injection (in `phases.py`)*: Would mix reference content with per-view/per-dashboard context. System prompt is the correct place for persistent reference material.
- *Selective section injection*: Would require parsing the reference by section. Adds complexity with marginal token savings that don't matter for the POC.

**Rationale**: System prompts are cached by most LLM providers (OpenAI prompt caching, Anthropic cache_control). Placing the reference there means the ~15-20k tokens are cached after the first call in a pipeline run, so subsequent view/dashboard calls within the same run pay near-zero additional cost.

### 2. Load at module level vs. per-call

**Decision**: Load the file once at module import time in `prompts.py` using `Path(__file__).parent... .read_text()`. Store as a module-level constant `_LOOKML_REFERENCE`. Append to the two prompt constants at module level.

**Alternatives considered**:
- *Lazy loading per `get_system_prompt()` call*: Adds I/O on every call. Unnecessary since the file is static.
- *Config-based opt-in*: Adds config surface. Not needed for POC.

**Rationale**: Matches existing pattern — `GENERATE_SYSTEM_PROMPT` is already a module-level constant. Extending it at module level is the simplest, most consistent approach.

### 3. File location

**Decision**: Move `lookml-reference.txt` from the repo root to `src/tableau_migrate/knowledge/lookml/lookml-reference.txt`. Reference it via `Path` relative to `prompts.py`.

**Alternatives considered**:
- *Keep at repo root*: Works but the file semantically belongs with the knowledge base.
- *Convert to `.md`*: Not needed — the file is loaded programmatically, not by the `.md`-globbing search tool.

**Rationale**: Co-locating with the knowledge base makes the project structure self-documenting. The path from `prompts.py` to the knowledge dir is stable (`../../knowledge/lookml/`).

### 4. Dashboard knowledge file for search tool

**Decision**: Extract §22 (LookML Dashboard Syntax) into a new `knowledge/lookml/syntax/dashboards.md`. This is a standalone `.md` file picked up by `_load_md_files` in `search.py` with zero code changes.

**Rationale**: The search tool globs `*.md` in its configured directories. Adding a file is all that's needed. This benefits any phase that calls `search_lookml_docs("dashboard ...")`.

## Risks / Trade-offs

- **Prompt length** → ~15-20k tokens added to every generate-phase LLM call. Mitigation: provider-side prompt caching amortises this; acceptable for POC.
- **File-not-found at import time** → If the reference file is missing, `prompts.py` import fails. Mitigation: wrap in try/except, log a warning, and fall back to empty string so the pipeline still runs without the reference.
- **Reference staleness** → The reference is a static snapshot of LookML syntax. Mitigation: file is in-repo and can be updated like any other knowledge base file. Not a concern for POC.
