## MODIFIED Requirements

### Requirement: migrate command executes the pipeline
The `migrate` CLI command SHALL delegate all pipeline execution to `run_pipeline()` and SHALL NOT build `initial_state` or invoke the graph directly.

#### Scenario: migrate calls run_pipeline
- **WHEN** `tableau-migrate migrate <file> --output <dir>` is invoked
- **THEN** `run_pipeline(input_path=<file>, output_dir=<dir>, mode="auto")` is called

#### Scenario: migrate accepts a folder as input
- **WHEN** `tableau-migrate migrate <folder> --output <dir>` is invoked with a directory
- **THEN** `run_pipeline(input_path=<folder>, ...)` is called without error

### Requirement: analyze command uses stop_after flag
The `analyze` CLI command SHALL call `run_pipeline(stop_after="analyze")` rather than building its own `initial_state`.

#### Scenario: analyze passes stop_after
- **WHEN** `tableau-migrate analyze <file> --output <dir>` is invoked
- **THEN** `run_pipeline(input_path=<file>, output_dir=<dir>, stop_after="analyze")` is called

### Requirement: --debug flag configures logging before pipeline execution
Both `migrate` and `analyze` commands SHALL accept a `--debug` flag that configures Python `logging` to `DEBUG` level for the `tableau_migrate.agent` logger. This setup SHALL happen in `cli.py` before `run_pipeline()` is called, so it covers the full pipeline execution.

#### Scenario: migrate --debug activates debug logging
- **WHEN** `tableau-migrate migrate <file> --output <dir> --debug` is invoked
- **THEN** `logging.getLogger("tableau_migrate.agent")` has level `DEBUG` set before `run_pipeline()` is called

#### Scenario: analyze --debug activates debug logging
- **WHEN** `tableau-migrate analyze <file> --output <dir> --debug` is invoked
- **THEN** `logging.getLogger("tableau_migrate.agent")` has level `DEBUG` set before `run_pipeline()` is called

#### Scenario: debug flag is CLI-only concern
- **WHEN** `run_pipeline()` is called without the debug flag
- **THEN** `run_pipeline()` does not configure or mutate any logging handlers

## REMOVED Requirements

### Requirement: build_result defined in cli.py
**Reason**: `build_result()` is pipeline logic, not CLI logic. Moved to `pipeline.py`.
**Migration**: Import from `tableau_migrate.pipeline` instead of `tableau_migrate.cli`.
