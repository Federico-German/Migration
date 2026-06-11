## ADDED Requirements

### Requirement: LookML reference loaded at module level
The system SHALL load the LookML reference file from `src/tableau_migrate/knowledge/lookml/lookml-reference.txt` once at `prompts.py` module import time and store its contents in a module-level constant.

#### Scenario: Reference file exists and is loaded
- **WHEN** `prompts.py` is imported
- **THEN** the module-level constant `_LOOKML_REFERENCE` contains the full text content of `lookml-reference.txt`

#### Scenario: Reference file is missing
- **WHEN** `prompts.py` is imported and `lookml-reference.txt` does not exist at the expected path
- **THEN** `_LOOKML_REFERENCE` is set to an empty string
- **AND** a warning is logged

### Requirement: Generate system prompt includes LookML reference
The `GENERATE_SYSTEM_PROMPT` returned by `get_system_prompt("generate")` SHALL include the full LookML reference content appended after the existing prompt instructions.

#### Scenario: Generate prompt contains reference content
- **WHEN** `get_system_prompt("generate")` is called
- **THEN** the returned string contains the original generate instructions
- **AND** the returned string contains a `## LookML Complete Reference` section with the reference content

#### Scenario: Generate prompt still works without reference file
- **WHEN** `get_system_prompt("generate")` is called and `_LOOKML_REFERENCE` is empty
- **THEN** the returned string contains the original generate instructions unchanged

### Requirement: Dashboard enrichment system prompt includes LookML reference
The `DASHBOARD_ENRICH_SYSTEM_PROMPT` returned by `get_system_prompt("generate_dashboard")` SHALL include the full LookML reference content appended after the existing prompt instructions.

#### Scenario: Dashboard enrichment prompt contains reference content
- **WHEN** `get_system_prompt("generate_dashboard")` is called
- **THEN** the returned string contains the original dashboard enrichment instructions
- **AND** the returned string contains a `## LookML Complete Reference` section with the reference content

#### Scenario: Dashboard enrichment prompt still works without reference file
- **WHEN** `get_system_prompt("generate_dashboard")` is called and `_LOOKML_REFERENCE` is empty
- **THEN** the returned string contains the original dashboard enrichment instructions unchanged

### Requirement: Reference is not injected into non-generation phases
Phases that do not write LookML (ingest, analyze, validate, describe) SHALL NOT have the reference appended to their system prompts.

#### Scenario: Analyze prompt does not contain reference
- **WHEN** `get_system_prompt("analyze")` is called
- **THEN** the returned string does NOT contain `## LookML Complete Reference`

#### Scenario: Validate prompt does not contain reference
- **WHEN** `get_system_prompt("validate")` is called
- **THEN** the returned string does NOT contain `## LookML Complete Reference`
