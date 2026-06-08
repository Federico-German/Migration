## MODIFIED Requirements

### Requirement: CLI serve subcommand
The CLI SHALL provide a `serve` subcommand that starts the FastAPI server with uvicorn, serving both the API and the built frontend.

#### Scenario: Start server with default settings
- **GIVEN** the user has a built frontend in `ui/out/`
- **WHEN** `tableau-migrate serve --output-dir ./output` is run
- **THEN** uvicorn starts on `http://localhost:8000` serving the API at `/api/` and the static frontend at `/`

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
