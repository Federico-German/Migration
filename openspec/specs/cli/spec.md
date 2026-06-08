## ADDED Requirements

### Requirement: Provide analyze, migrate, and validate commands

The system SHALL expose a CLI named `tableau-migrate` with at least the subcommands `analyze`, `migrate`, and `validate`.

#### Scenario: analyze subcommand
- **WHEN** the user runs `tableau-migrate analyze <input.twb> --output <dir>`
- **THEN** the CLI invokes the LangGraph agent graph for the ingest and analyze phases only, and writes `inventory.json`, `normalized_semantic_model.json`, `semantic_graph.json`, and report stubs under `<dir>` without generating LookML

#### Scenario: analyze does not import ingestion or semantic modules directly
- **WHEN** the `analyze` subcommand executes
- **THEN** it delegates to the agent graph and does NOT directly call `load_workbook`, `extract_inventory`, `normalize_inventory`, or `build_graph` from the ingestion/semantic modules

#### Scenario: migrate subcommand in auto mode
- **WHEN** the user runs `tableau-migrate migrate <input> --target lookml --mode auto --output <dir>`
- **THEN** the CLI invokes the LangGraph agent graph for all phases (ingest, analyze, generate, validate) and writes all required artifacts under `<dir>` via `write_run_artifacts()`

#### Scenario: migrate subcommand in assisted mode
- **WHEN** the user runs `tableau-migrate migrate <input> --target lookml --mode assisted --output <dir>`
- **THEN** the CLI runs the full pipeline until a decision request is emitted (or completion), writes pending decision requests under `<dir>/decisions/pending/`, and exits with a documented non-zero exit code that distinguishes "paused for decision" from "error"

#### Scenario: validate subcommand
- **WHEN** the user runs `tableau-migrate validate <output-dir>`
- **THEN** the CLI runs the validation framework against `<output-dir>` and writes `reports/validation_report.md` under that directory

### Requirement: Support output directory and config file selection

The system SHALL accept an `--output <dir>` parameter (required for analyze and migrate) and an optional `--config <path>` parameter.

#### Scenario: Output directory is created if missing
- **WHEN** `--output` references a non-existent directory
- **THEN** the CLI creates the directory before writing artifacts

#### Scenario: Config file overrides defaults
- **WHEN** `--config <path>` is supplied
- **THEN** values from the YAML config override the documented defaults; values not present fall back to the defaults

### Requirement: Reject unsupported migration targets

The system SHALL accept only `lookml` as the value for `--target` in this POC and SHALL return a structured error for any other value.

#### Scenario: Unsupported target rejected
- **WHEN** the user runs `tableau-migrate migrate <input> --target dbt --output <dir>`
- **THEN** the CLI returns a structured error and does not start the workflow

### Requirement: Exit codes are documented and stable

The system SHALL use distinct, documented exit codes for: success, configuration error, ingestion error, validation failure, and assisted-mode paused-for-decision.

#### Scenario: Distinct exit codes
- **WHEN** each of the listed conditions occurs
- **THEN** the CLI exits with the documented numeric exit code for that condition

### Requirement: CLI serve subcommand

The CLI SHALL provide a `serve` subcommand that starts the FastAPI server with uvicorn, serving the API and migration output directory.

#### Scenario: Start server with default settings
- **GIVEN** a valid output directory
- **WHEN** `tableau-migrate serve --output-dir ./output` is run
- **THEN** uvicorn starts on `http://localhost:8000` serving the API at `/api/`

#### Scenario: Custom port
- **GIVEN** port 8000 is occupied
- **WHEN** `tableau-migrate serve --output-dir ./output --port 9000` is run
- **THEN** uvicorn starts on `http://localhost:9000`

#### Scenario: Missing output directory
- **GIVEN** the directory `./nonexistent` does not exist
- **WHEN** `tableau-migrate serve --output-dir ./nonexistent` is run
- **THEN** the CLI prints an error message and exits with a non-zero exit code

#### Scenario: Open browser flag
- **GIVEN** the server is starting
- **WHEN** `tableau-migrate serve --output-dir ./output --open` is run
- **THEN** the server starts and the default browser opens `http://localhost:8000`
