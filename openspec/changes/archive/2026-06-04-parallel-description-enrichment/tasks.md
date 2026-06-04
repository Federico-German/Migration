## 1. Schemas

- [x] 1.1 RED: Write tests for `FieldDescription` and `DescriptionBatch` Pydantic schemas — validate field types, required fields, and serialization
- [x] 1.2 GREEN: Add `FieldDescription(name: str, description: str)` and `DescriptionBatch(descriptions: list[FieldDescription])` to `src/tableau_migrate/agent/schemas.py`
- [x] 1.3 Verify tests pass

## 2. Description prompt

- [x] 2.1 RED: Write test that `get_system_prompt("describe")` returns a non-empty string containing key phrases (e.g., "business-intent", "one-line")
- [x] 2.2 GREEN: Add `DESCRIBE_SYSTEM_PROMPT` to `src/tableau_migrate/agent/prompts.py` and wire it into `get_system_prompt()`
- [x] 2.3 Verify tests pass

## 3. Core enrichment function

- [x] 3.1 RED: Write tests for `_enrich_descriptions()` helper — mock LLM returning `DescriptionBatch` via `.batch()`, verify: descriptions merged into fields, `None` descriptions remain for fields LLM skipped, already-described fields not overwritten, empty undescribed list skips LLM call entirely
- [x] 3.2 RED: Write tests for slim field payload — verify only `name`, `original_name`, `lookml_type`, `datatype`, `sql`, `formula` are sent to LLM
- [x] 3.3 RED: Write tests for batching — verify fields are split into chunks of `batch_size`, `.batch()` called with `max_concurrency` config
- [x] 3.4 GREEN: Implement `_enrich_descriptions(llm, fields, ds_name, batch_size=50, max_concurrency=5)` in `src/tableau_migrate/agent/descriptions.py`
- [x] 3.5 Verify all tests pass

## 4. Error handling and graceful degradation

- [x] 4.1 RED: Write tests for individual batch failure — verify successful batches still merge, failed batch fields remain `description: None`
- [x] 4.2 RED: Write test for total failure — verify function returns empty dict and logs error
- [x] 4.3 GREEN: Add try/except handling around `.batch()` call and per-result processing in `_enrich_descriptions()`
- [x] 4.4 Verify tests pass

## 5. Analyze phase wiring

- [x] 5.1 RED: Write integration test — mock LLM that returns no descriptions in ReAct loop, verify `_enrich_descriptions` is called and fields receive descriptions
- [x] 5.2 RED: Write test that ReAct-provided descriptions are not overwritten by the batch pass
- [x] 5.3 GREEN: Wire `_enrich_descriptions()` into `run_analyze_phase()` after ReAct loop, before `EnrichedSemanticModel` validation
- [x] 5.4 Verify tests pass

## 6. Token tracking and logging

- [x] 6.1 RED: Write test that reasoning record includes description enrichment token usage and coverage ratio
- [x] 6.2 GREEN: Aggregate token usage from `.batch()` responses and add to reasoning record; log coverage ratio via run_logger
- [x] 6.3 Verify tests pass

## 7. Integration verification

- [x] 7.1 Run the evaluation notebook (`notebooks/evaluate_pipeline.ipynb`) against the Salesforce workbook and verify description coverage increased from 9/336 to ~330+/336
- [x] 7.2 Verify total token usage increase is within expected range (~18-20K additional)
- [x] 7.3 Verify total latency increase is within expected range (~3-5s additional)
