## Why

The pipeline produces valid, schema-conformant output but only 9 out of 336 fields receive descriptions. The analyze phase's ReAct loop naturally prioritizes reclassification and relationship inference — writing 336 field descriptions in a single `update_semantic_model` call would exceed practical output token limits. A dedicated description enrichment pass using parallel batched structured output calls would bring coverage to ~100% with minimal added latency (~3-4s) and modest token cost (~18-20K tokens).

## What Changes

- Add a batched description enrichment step inside the analyze phase, after the ReAct loop completes
- Use `llm.with_structured_output()` with a lightweight Pydantic schema to get descriptions only
- Fire batches in parallel via LangChain's `.batch(max_concurrency=N)` to minimize latency
- Merge generated descriptions back into the semantic model before schema validation
- Add a dedicated system prompt for description generation (focused, concise)
- Track description enrichment token usage in the reasoning record

## Capabilities

### New Capabilities
- `description-enrichment`: Parallel batched LLM pass that generates business-intent descriptions for all undescribed fields in the semantic model after the ReAct enrichment loop

### Modified Capabilities
- `semantic-analysis`: The analyze phase gains a post-ReAct description enrichment step; description coverage becomes a tracked metric in reasoning records

## Impact

- **Code**: `src/tableau_migrate/agent/phases.py` (new step in `run_analyze_phase`), new module or functions for batching and description schema
- **Prompts**: `src/tableau_migrate/agent/prompts.py` — new `DESCRIBE_SYSTEM_PROMPT`
- **Schemas**: `src/tableau_migrate/agent/schemas.py` — new `FieldDescription` and `DescriptionBatch` Pydantic models
- **Token budget**: ~18-20K additional tokens per run (~$0.05), bringing total from ~324K to ~344K
- **Latency**: ~3-4s additional (7 batches at concurrency 5)
- **Dependencies**: No new dependencies — uses existing `langchain-openai` `.batch()` and `.with_structured_output()`
