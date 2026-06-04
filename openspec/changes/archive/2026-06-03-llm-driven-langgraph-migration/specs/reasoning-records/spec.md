## ADDED Requirements

### Requirement: Structured reasoning record format
Each LLM decision SHALL produce a reasoning record with the following fields: id, phase, object_id, object_context, decision, reasoning_chain (ordered list of reasoning steps), alternatives_considered (list of options with rejection reasons), confidence, output, model, and token_usage.

#### Scenario: Complete reasoning record produced
- **WHEN** the LLM classifies a field as `calculated_measure`
- **THEN** a reasoning record is appended to the log with all required fields populated

#### Scenario: Reasoning chain is ordered
- **WHEN** a reasoning record is produced
- **THEN** the `reasoning_chain` field contains an ordered list of strings representing the steps of the LLM's reasoning

#### Scenario: Alternatives documented
- **WHEN** a reasoning record is produced
- **THEN** `alternatives_considered` contains at least one alternative with the option name and a `rejected_because` explanation

### Requirement: Append-only reasoning log
The reasoning log SHALL be append-only throughout the graph execution. Records from all phases (analyze, generate, validate) SHALL be accumulated in the same log.

#### Scenario: Records accumulate across phases
- **WHEN** the analyze phase produces 10 reasoning records and the generate phase produces 5
- **THEN** the final reasoning log contains all 15 records in chronological order

#### Scenario: Records are never overwritten
- **WHEN** the validation feedback loop causes regeneration
- **THEN** new reasoning records are appended; previous records remain unchanged

### Requirement: Token usage tracking
Each reasoning record SHALL include `token_usage` with `prompt` and `completion` token counts for the LLM call that produced the decision.

#### Scenario: Token counts recorded
- **WHEN** the LLM produces a classification decision
- **THEN** the reasoning record includes the prompt and completion token counts from the API response

### Requirement: Reasoning log persistence
The reasoning log SHALL be serialized to a JSON file as part of the migration output artifacts.

#### Scenario: Reasoning log written to output
- **WHEN** a migration run completes
- **THEN** a `reasoning_log.json` file is written to the output directory containing all reasoning records

#### Scenario: No secrets in reasoning log
- **WHEN** the reasoning log is written
- **THEN** no API keys, passwords, connection strings, or other sensitive data appears in the file
