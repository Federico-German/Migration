## 1. Category-to-LookML Mapping and Baseline Builder

- [x] 1.1 **RED**: Write tests for the category-to-lookml-type mapping table — cover all `ClassificationResult.category` values (`dimension`, `measure`, `date_dimension_group`, `calculated_dimension`, `calculated_measure`, `unsupported`, `needs_human_review`), measure_type inference from datatype, and unknown category default
- [x] 1.2 **GREEN**: Implement `CATEGORY_TO_LOOKML_MAP` and `_infer_measure_type()` in `src/tableau_migrate/agent/baseline.py`
- [x] 1.3 **RED**: Write tests for `_rehydrate_datasource()` — round-trip `DatasourceInventory` through `model_dump()` / `model_validate()`, including redacted connection fields
- [x] 1.4 **GREEN**: Implement `_rehydrate_datasource()` in `baseline.py`
- [x] 1.5 **RED**: Write tests for `build_deterministic_baseline(ds_dict)` — plain fields (string, integer, boolean dimensions; measures), date/datetime fields (dimension_group + timeframes), calculated fields (supported formula → sql, unsupported → flagged), mixed datasource producing a valid `EnrichedSemanticModel`, and zero LLM calls assertion
- [x] 1.6 **GREEN**: Implement `build_deterministic_baseline()` — normalize fields, classify each, translate formulas, assemble `FieldSchema` dicts, wrap in `ViewSchema` and `EnrichedSemanticModel` structure
- [x] 1.7 **REFACTOR**: Extract shared constants, ensure module imports are clean, add docstrings

## 2. Integration with Analyze Phase

- [x] 2.1 **RED**: Write test for `run_analyze_phase` with a mock LLM that returns empty/invalid responses — assert it still produces a non-empty semantic model with views (baseline fallback)
- [x] 2.2 **RED**: Write test for `run_analyze_phase` with a mock LLM that successfully enriches — assert LLM-enriched fields have descriptions and the baseline structure is preserved
- [x] 2.3 **GREEN**: Modify `run_analyze_phase` in `phases.py` — call `build_deterministic_baseline()` before the ReAct loop, seed `store = {"model": baseline_dump}`, use baseline as fallback after loop
- [x] 2.4 **GREEN**: Remove the `llm.with_structured_output()` fallback path (lines 114-122 in current phases.py)
- [x] 2.5 **GREEN**: Replace `except Exception: pass` with `except Exception as exc:` + logger.emit of the error details
- [x] 2.6 **REFACTOR**: Simplify the three-tier resolution to: try store model → fall back to baseline (no more empty model path)

## 3. Analyze Prompt Update

- [x] 3.1 **RED**: Write test asserting the analyze system prompt contains the word "enrich" and does NOT instruct the LLM to "classify every field" from scratch
- [x] 3.2 **GREEN**: Rewrite `ANALYZE_SYSTEM_PROMPT` in `prompts.py` — instruct LLM to read the baseline via `read_semantic_model`, enrich with descriptions/relationships/naming, and not reclassify high-confidence fields
- [x] 3.3 **GREEN**: Update the user message construction in `run_analyze_phase` — include a summary of baseline stats (N fields classified, M needing review) instead of the full raw datasource JSON dump

## 4. Salesforce Workbook Smoke Test

- [x] 4.1 Write an integration test using `tests/fixtures/salesforce_open_pipeline.twbx` that runs the full ingest → analyze pipeline (with LLM disabled/mocked) and asserts: at least 1 view, field count > 0, no empty semantic model
- [ ] 4.2 Run `run_salesforce.py` end-to-end and verify the output has views and artifacts (manual verification, document results)
