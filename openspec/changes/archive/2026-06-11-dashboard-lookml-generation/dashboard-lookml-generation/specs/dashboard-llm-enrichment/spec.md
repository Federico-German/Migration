## ADDED Requirements

### Requirement: LLM enrichment of deterministic dashboard baselines

The generate phase SHALL run a ReAct loop to enrich each deterministic dashboard baseline with improved titles, element descriptions, a dashboard-level description, and inferred filter/listen blocks. The enriched content SHALL be written to `lookml/dashboards/` as the final output.

#### Scenario: Dashboard element titles are enriched
- **WHEN** a deterministic baseline has an element with `title: "Revenue by Category"`
- **THEN** the LLM MAY produce a more descriptive title such as `title: "Revenue Breakdown by Product Category"` while preserving the element's structural validity

#### Scenario: Dashboard-level description is added
- **WHEN** a deterministic baseline has no `description` property
- **THEN** the enriched output SHALL include a `description` summarizing the dashboard's purpose based on its elements and fields

#### Scenario: Element descriptions are added
- **WHEN** a deterministic baseline element has no `note` or `description`
- **THEN** the enriched output MAY include a `note` block describing the element's analytical purpose

#### Scenario: Enrichment uses the enriched semantic model for context
- **WHEN** the LLM enrichment loop runs for a dashboard
- **THEN** the LLM receives the enriched semantic model (views, fields with descriptions) alongside the baseline content so it can write context-aware descriptions

#### Scenario: Enrichment fallback to baseline on LLM failure
- **WHEN** the LLM ReAct loop fails (timeout, invalid output, or exception)
- **THEN** the deterministic baseline content SHALL be used as the final output in `lookml/dashboards/` and a warning SHALL be logged

#### Scenario: Enrichment fallback to baseline on invalid LookML
- **WHEN** the LLM produces dashboard LookML that fails `validate_lookml_syntax`
- **THEN** the deterministic baseline content SHALL be used as the final output

#### Scenario: Reasoning record created per dashboard enrichment
- **WHEN** the LLM enrichment loop completes for a dashboard
- **THEN** a `ReasoningRecord` SHALL be appended to the reasoning log with phase `"generate"`, the dashboard name, token usage, and the enrichment decisions made

### Requirement: Dashboard enrichment system prompt

The system SHALL provide a `DASHBOARD_ENRICH_SYSTEM_PROMPT` in `agent/prompts.py` that instructs the LLM to enrich a deterministic dashboard baseline.

#### Scenario: Prompt registered in phase prompt map
- **WHEN** `get_system_prompt("generate_dashboard")` is called
- **THEN** it returns the `DASHBOARD_ENRICH_SYSTEM_PROMPT` string

#### Scenario: Prompt instructs use of write_lookml_file tool
- **WHEN** the prompt is read
- **THEN** it contains a mandatory instruction to call `write_lookml_file` with the enriched content
