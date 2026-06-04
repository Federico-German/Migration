## ADDED Requirements

### Requirement: read_twb_file tool
The system SHALL expose a `read_twb_file(path: str) -> dict` LangGraph tool that parses a `.twb` or `.twbx` file and returns the raw inventory as a structured dictionary.

#### Scenario: Parse .twb file
- **WHEN** the agent calls `read_twb_file("/path/to/workbook.twb")`
- **THEN** the tool returns a dict containing dashboards, worksheets, datasources, fields, calculated fields, and parameters extracted from the XML

#### Scenario: Parse .twbx file
- **WHEN** the agent calls `read_twb_file("/path/to/workbook.twbx")`
- **THEN** the tool extracts the packaged `.twb` from the zip and returns the same structured dict

#### Scenario: Invalid file returns error
- **WHEN** the agent calls `read_twb_file("/path/to/invalid.txt")`
- **THEN** the tool returns a structured error message without crashing the agent

### Requirement: write_lookml_file tool
The system SHALL expose a `write_lookml_file(path: str, content: str) -> dict` LangGraph tool that writes a `.lkml` file to the output directory and returns a confirmation.

#### Scenario: Write view file
- **WHEN** the agent calls `write_lookml_file("views/orders.view.lkml", content)`
- **THEN** the file is written to `{output_dir}/lookml/views/orders.view.lkml` and a success confirmation is returned

#### Scenario: Parent directories created
- **WHEN** the target directory does not exist
- **THEN** the tool creates parent directories before writing the file

### Requirement: validate_lookml_syntax tool
The system SHALL expose a `validate_lookml_syntax(content: str) -> dict` LangGraph tool that checks LookML content for syntax errors and returns a pass/fail result with details.

#### Scenario: Valid LookML passes
- **WHEN** the agent calls `validate_lookml_syntax` with syntactically correct LookML
- **THEN** the tool returns `{"valid": true, "errors": []}`

#### Scenario: Invalid LookML fails with details
- **WHEN** the agent calls `validate_lookml_syntax` with LookML containing syntax errors
- **THEN** the tool returns `{"valid": false, "errors": ["description of each error"]}`

### Requirement: check_field_references tool
The system SHALL expose a `check_field_references(content: str, known_fields: list[str]) -> dict` LangGraph tool that verifies all `${field_name}` references in LookML content resolve to known fields.

#### Scenario: All references valid
- **WHEN** the LookML content references `${sales}` and `${profit}` and both are in the known fields list
- **THEN** the tool returns `{"valid": true, "unresolved": []}`

#### Scenario: Unresolved reference detected
- **WHEN** the LookML content references `${nonexistent_field}` which is not in the known fields list
- **THEN** the tool returns `{"valid": false, "unresolved": ["nonexistent_field"]}`

### Requirement: read_semantic_model tool
The system SHALL expose a `read_semantic_model() -> dict` LangGraph tool that reads the current enriched semantic model from the graph state.

#### Scenario: Model available after analyze phase
- **WHEN** the agent calls `read_semantic_model` after the analyze phase has completed
- **THEN** the tool returns the full enriched semantic model dict

### Requirement: update_semantic_model tool
The system SHALL expose an `update_semantic_model(model: dict) -> dict` LangGraph tool that writes the enriched semantic model to the graph state.

#### Scenario: Model updated in state
- **WHEN** the agent calls `update_semantic_model` with an enriched semantic model
- **THEN** the `semantic_model` field in `MigrationState` is updated with the provided model

### Requirement: Combined tool set
The system SHALL combine custom Python tools and optional Tableau MCP tools into a single tool list provided to the LangGraph `ToolNode`. MCP tools SHALL only be included when Tableau Server credentials are configured.

#### Scenario: Offline mode tool set
- **WHEN** no Tableau Server credentials are configured
- **THEN** the tool set includes only custom Python tools (read_twb_file, search_*_docs, write_lookml_file, validate_lookml_syntax, check_field_references, read/update_semantic_model)

#### Scenario: Live mode tool set
- **WHEN** Tableau Server credentials are configured
- **THEN** the tool set includes both custom Python tools and all Tableau MCP tools (list-datasources, get-datasource-metadata, query-datasource, etc.)
