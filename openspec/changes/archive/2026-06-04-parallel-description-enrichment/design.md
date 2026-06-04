## Context

The analyze phase runs a ReAct loop per datasource that enriches a deterministic baseline. In practice, the LLM focuses on reclassification and relationship inference — only 9 out of 336 fields received descriptions in the Salesforce Open Pipeline evaluation run. The root cause is an architectural mismatch: writing 336 complete field dicts in a single `update_semantic_model` tool call exceeds practical LLM output limits.

The existing overlay merge in `_merge_semantic_model` already supports partial updates — enriched fields are overlaid onto the baseline. This means a post-loop pass that only sets `description` per field integrates cleanly.

## Goals / Non-Goals

**Goals:**
- Achieve ~100% description coverage for all fields in the semantic model
- Add minimal latency by parallelizing LLM calls across batches
- Keep the description enrichment within the analyze phase (no new graph node)
- Track description enrichment token usage and coverage in reasoning records

**Non-Goals:**
- Refactoring the ReAct loop itself — it continues to handle reclassification, naming, relationships
- Adding async to the entire pipeline — we use LangChain's sync `.batch()` which uses threads internally
- Generating descriptions in the generate phase — descriptions are a semantic model concern
- Guaranteeing 100% coverage — LLM may skip a few; we log the coverage ratio

## Decisions

### Decision 1: LangChain `.batch()` with `max_concurrency` for parallel LLM calls

**Choice**: Use `llm.with_structured_output(Schema).batch(inputs, config={"max_concurrency": 5})`

**Alternatives considered**:
- `asyncio.gather` with `.ainvoke()` — requires async refactor of `run_analyze_phase`; unnecessary since `.batch()` handles threading internally
- `concurrent.futures.ThreadPoolExecutor` — manual pool management; `.batch()` does exactly this under the hood
- Stronger ReAct prompt — unreliable; LLM still hits output token limits on large field sets

**Rationale**: `.batch()` is idiomatic LangChain, requires zero infrastructure changes, and `ChatOpenAI` uses thread-safe `httpx`. OpenAI rate limits for gpt-4.1 (500-10K RPM) easily accommodate 7 concurrent requests.

### Decision 2: Structured output with lightweight Pydantic schema

**Choice**: New `FieldDescription(name, description)` and `DescriptionBatch(descriptions: list[FieldDescription])` schemas in `schemas.py`. Use `llm.with_structured_output(DescriptionBatch)` — no tool calls, single input→output per batch.

**Alternatives considered**:
- Reuse `FieldSchema` — too heavy (17 fields); LLM would waste tokens on unchanged fields
- Free-form text output + parsing — fragile, loses type safety
- Add descriptions to the ReAct loop prompt — already tried; LLM prioritizes other tasks

**Rationale**: Structured output with a minimal schema is fast (~1-2s per batch), reliable (constrained response format), and produces exactly the data needed.

### Decision 3: Batch size of 50 fields, slim field payloads

**Choice**: Send batches of ~50 fields. Per field, include only: `name`, `original_name`, `lookml_type`, `datatype`, `sql`, `formula`. Omit `confidence`, `hidden`, `timeframes`, etc.

**Rationale**: 50 fields × ~35 tokens/field = ~1,750 input tokens per batch. Output is ~750 tokens (50 × 15). Well within limits. Slim payloads reduce cost and keep the LLM focused on generating descriptions from semantically meaningful attributes.

### Decision 4: Post-ReAct, pre-validation placement

**Choice**: Run the description pass after the ReAct loop succeeds and before `EnrichedSemanticModel` validation. Descriptions from the ReAct loop take precedence (already set); the batch pass only fills `None` descriptions.

```
run_analyze_phase (per datasource):
  1. build_deterministic_baseline()
  2. ReAct loop (reclassify, relationships, name improvement)
  3. ★ _enrich_descriptions() — parallel batched structured output
  4. EnrichedSemanticModel validation
```

**Rationale**: The ReAct loop may set high-quality descriptions for complex fields. The batch pass fills the remaining ~327 gaps without overwriting LLM-crafted descriptions.

### Decision 5: Dedicated description prompt

**Choice**: A concise system prompt (`DESCRIBE_SYSTEM_PROMPT`) focused solely on generating one-line business-intent descriptions. No reclassification, no relationship inference, no naming.

**Rationale**: A focused prompt with a single task produces higher quality output per token. The datasource name is included in the user message for domain context.

## Risks / Trade-offs

- **Rate limits on high-tier models** → Mitigation: `max_concurrency` is configurable; default 5 is conservative. Can be reduced to 2-3 if needed.
- **LLM returns fewer descriptions than fields in a batch** → Mitigation: Log coverage ratio; undescribed fields remain with `description: None` (graceful degradation, same as today).
- **Token cost increases ~6%** → Mitigation: ~18-20K tokens at ~$0.05 is negligible vs the 324K base cost.
- **Descriptions may be generic for simple columns** → Acceptable trade-off; even "The account identifier for this record" is better than `None`. The ReAct loop already sets high-quality descriptions for complex fields.
- **Batch size may need tuning for very large workbooks (1000+ fields)** → Mitigation: batch_size is a parameter; can be adjusted without code changes.
