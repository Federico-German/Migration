## Why

The LLM-driven generate and dashboard enrichment phases produce LookML with limited syntax knowledge. Today the LLM relies on small inline examples in system prompts (~8-line dashboard snippet) and an on-demand `search_lookml_docs` tool backed by keyword search over ~5 markdown files with a 4k-char truncation limit. Critical topics — dashboard syntax, Liquid templating, filter expressions, aggregate awareness, refinements — have **no knowledge base coverage at all**. A comprehensive 2144-line LookML reference (`lookml-reference.txt`) has been authored but is not wired into the pipeline. Injecting it directly into the system prompts for LookML-writing phases will give the LLM complete, always-available grounding without relying on tool calls or keyword matching.

## What Changes

- **Inject full LookML reference into generate-phase system prompts**: Load `lookml-reference.txt` at module level in `prompts.py` and append it to `GENERATE_SYSTEM_PROMPT` and `DASHBOARD_ENRICH_SYSTEM_PROMPT` as a `## LookML Complete Reference` section.
- **Add dashboard knowledge to the search tool**: Create `knowledge/lookml/syntax/dashboards.md` from reference §22 so `search_lookml_docs` can return dashboard-specific results for any phase.
- **Relocate reference file**: Move `lookml-reference.txt` into `src/tableau_migrate/knowledge/lookml/` so it lives alongside the knowledge base it supplements.

## Capabilities

### New Capabilities
- `lookml-reference-prompt-injection`: Loading the LookML reference file and appending it to LLM system prompts for the generate and dashboard enrichment phases.

### Modified Capabilities
- `knowledge-base`: Adding a `dashboards.md` file to the LookML syntax knowledge base so `search_lookml_docs` covers dashboard topics.

## Non-goals

- Optimising token cost — this is a POC; full reference injection is acceptable.
- Replacing the existing knowledge base files — they contain migration-specific notes that the reference does not duplicate.
- Changing the `search_lookml_docs` tool interface or search algorithm.
- Injecting the reference into the analyze or validate phases — they don't write LookML directly.

## Impact

- **`src/tableau_migrate/agent/prompts.py`** — loads reference file, appends to two prompt constants.
- **`src/tableau_migrate/knowledge/lookml/`** — new `lookml-reference.txt` (relocated) and new `syntax/dashboards.md`.
- **Token usage** — generate-phase LLM calls gain ~15-20k input tokens per invocation from the reference. Acceptable for POC.
- **Tests** — unit tests for prompt content (`test_agent_llm.py` or similar) must verify the reference is present in the returned prompts.
- Touches existing specs: `knowledge-base`, `llm-lookml-generation`.
