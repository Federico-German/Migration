## MODIFIED Requirements

### Requirement: LLM-driven semantic analysis
The analyze phase SHALL run the deterministic baseline builder first to produce a valid `EnrichedSemanticModel` from the raw inventory, then use the LLM to enrich it via a ReAct loop, then run a parallel batched description enrichment pass to fill undescribed fields. The LLM enriches — it does not replace — the deterministic classification, normalization, and formula translation. If the LLM fails or produces an invalid model, the deterministic baseline SHALL be used as-is.

#### Scenario: Enriched semantic model produced from raw inventory
- **WHEN** the analyze phase receives a raw inventory (from `.twb` parsing or MCP metadata)
- **THEN** it first builds a deterministic baseline model, then runs the LLM ReAct loop to enrich it, then runs the description enrichment pass, and produces an enriched semantic model containing views, fields, classifications, relationships, descriptions, and risk assessments

#### Scenario: Deterministic baseline always produces views
- **WHEN** the raw inventory contains at least one datasource with fields
- **THEN** the deterministic baseline produces at least one view with all fields classified, regardless of LLM availability

#### Scenario: LLM enrichment starts from baseline
- **WHEN** the ReAct loop runs for a datasource
- **THEN** the closure store is seeded with the deterministic baseline so the LLM can read and enrich it via `read_semantic_model` and `update_semantic_model`

#### Scenario: Description enrichment runs after ReAct loop
- **WHEN** the ReAct loop completes for a datasource
- **THEN** the system runs the description enrichment pass on undescribed fields before schema validation

#### Scenario: LLM failure falls back to baseline
- **WHEN** the LLM enrichment fails (ReAct loop produces an invalid model, Pydantic validation fails, or LLM is unavailable)
- **THEN** the deterministic baseline is used as the semantic model for that datasource and a reasoning record is logged explaining the fallback

#### Scenario: Structured output fallback removed
- **WHEN** the store model (from the ReAct loop) fails validation
- **THEN** the system falls back to the deterministic baseline directly, without making an additional `llm.with_structured_output()` call

#### Scenario: Exceptions are logged not swallowed
- **WHEN** Pydantic validation or LLM calls raise exceptions during the analyze phase
- **THEN** the exception details are emitted via the run logger before falling back
