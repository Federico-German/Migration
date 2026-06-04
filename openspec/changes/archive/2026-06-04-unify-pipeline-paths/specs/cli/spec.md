## MODIFIED Requirements

### Requirement: Provide analyze, migrate, and validate commands

The system SHALL expose a CLI named `tableau-migrate` with at least the subcommands `analyze`, `migrate`, and `validate`. Both `analyze` and `migrate` SHALL use the LangGraph agent graph as their execution engine. After a successful graph invocation, both commands SHALL call `write_run_artifacts()` to produce the required output files.

#### Scenario: analyze subcommand
- **WHEN** the user runs `tableau-migrate analyze <input.twb> --output <dir>`
- **THEN** the CLI invokes the LangGraph agent graph for the ingest and analyze phases only, and writes `inventory.json`, `normalized_semantic_model.json`, `semantic_graph.json`, and report stubs under `<dir>` without generating LookML

#### Scenario: migrate subcommand in auto mode
- **WHEN** the user runs `tableau-migrate migrate <input> --target lookml --mode auto --output <dir>`
- **THEN** the CLI invokes the LangGraph agent graph for all phases (ingest, analyze, generate, validate) and writes all required artifacts under `<dir>` via `write_run_artifacts()`

#### Scenario: migrate subcommand in assisted mode
- **WHEN** the user runs `tableau-migrate migrate <input> --target lookml --mode assisted --output <dir>`
- **THEN** the CLI runs the full pipeline until a decision request is emitted (or completion), writes pending decision requests under `<dir>/decisions/pending/`, and exits with a documented non-zero exit code that distinguishes "paused for decision" from "error"

#### Scenario: validate subcommand
- **WHEN** the user runs `tableau-migrate validate <output-dir>`
- **THEN** the CLI runs the validation framework against `<output-dir>` and writes `reports/validation_report.md` under that directory

#### Scenario: analyze does not import ingestion or semantic modules directly
- **WHEN** the `analyze` subcommand executes
- **THEN** it delegates to the agent graph and does NOT directly call `load_workbook`, `extract_inventory`, `normalize_inventory`, or `build_graph` from the ingestion/semantic modules
