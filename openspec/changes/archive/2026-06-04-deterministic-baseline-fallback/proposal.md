## Why

The analyze phase fails on real Tableau workbooks. Running against the Salesforce Open Pipeline workbook (328 fields, 8 calculated fields) produces 0 views and 0 artifacts. The LLM-only approach asks GPT-4o to classify all 328 fields from scratch in a single structured output call — an unreasonable task that silently fails. The tool currently only works with mock LLMs in tests. The existing deterministic pipelines (`classify_field`, `translate_formula`, `normalize_inventory`) are fully tested but completely disconnected from the agent.

## What Changes

- **Add a deterministic baseline builder** that converts raw inventory into a valid `EnrichedSemanticModel` using the existing `normalize_inventory()`, `classify_field()`, and `translate_formula()` pipelines. This always produces a non-empty model with views and classified fields.
- **Invert the analyze phase architecture**: the deterministic baseline runs first and always succeeds. The LLM enriches the baseline (descriptions, relationship inference, naming improvements, reclassification of ambiguous fields) rather than building the model from scratch.
- **Seed the ReAct loop store** with the baseline model so the LLM starts from a populated state instead of an empty dict.
- **Add safe fallback**: if the LLM corrupts or empties the model, fall back to the deterministic baseline rather than returning an empty `{"needs_human_review": True}`.
- **Fix silent exception swallowing** in `run_analyze_phase` — log actual errors from Pydantic validation and structured output failures instead of bare `except Exception: pass`.
- **Update the analyze system prompt** to shift the LLM's role from "classify everything" to "enrich this baseline model."

## Capabilities

### New Capabilities
- `deterministic-baseline`: Build a valid EnrichedSemanticModel from raw inventory using existing deterministic pipelines (normalize, classify, translate) without any LLM calls.

### Modified Capabilities
- `semantic-analysis`: The analyze phase now runs deterministic baseline first and uses the LLM for enrichment only. The LLM no longer replaces deterministic classification — it augments it. The current spec states the LLM "replaces mechanical normalization, rule-based classification, and regex-based formula translation" — this requirement is inverted.

## Impact

- **`src/tableau_migrate/agent/phases.py`**: `run_analyze_phase` restructured — calls baseline builder, seeds store, uses baseline as fallback.
- **`src/tableau_migrate/agent/prompts.py`**: `ANALYZE_SYSTEM_PROMPT` rewritten to instruct enrichment rather than full classification.
- **New module** `src/tableau_migrate/agent/baseline.py`: deterministic baseline builder bridging inventory models → `EnrichedSemanticModel`.
- **`src/tableau_migrate/agent/schemas.py`**: No schema changes expected — `EnrichedSemanticModel` is the target for both deterministic and LLM paths.
- **Existing deterministic modules** (`classification/rules.py`, `calculations/translator.py`, `semantic/normalize.py`): No changes — these are consumed as-is.
- **Tests**: New unit tests for baseline builder; updated integration tests for analyze phase with real workbook fixture.
