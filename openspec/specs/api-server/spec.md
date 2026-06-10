## ADDED Requirements

### Requirement: FastAPI application factory
The system SHALL provide a FastAPI application factory at `src/tableau_migrate/api/server.py` that creates a configured app instance with CORS enabled for localhost origins.

#### Scenario: App factory returns a FastAPI instance
- **GIVEN** no prior server state
- **WHEN** `create_app(output_root="/tmp/test-output")` is called
- **THEN** the return value is a `FastAPI` instance with CORS middleware allowing `http://localhost:3000`

#### Scenario: App factory accepts output root parameter
- **GIVEN** a directory `/tmp/runs` exists with subdirectories
- **WHEN** `create_app(output_root="/tmp/runs")` is called
- **THEN** all route handlers use `/tmp/runs` as the base directory for discovering migration runs

### Requirement: Upload and start migration
The system SHALL accept a `.twb` or `.twbx` file upload via `POST /api/migrations` and start a migration run in the background.

#### Scenario: Upload a valid .twb file
- **GIVEN** a valid `.twb` file and config JSON `{"mode": "auto", "target": "lookml"}`
- **WHEN** `POST /api/migrations` is called with the file as multipart form data
- **THEN** the server responds with `201 Created` and a JSON body containing `{"id": "<run_id>", "status": "running"}`
- **AND** the file is saved to `{output_root}/{run_id}/input/` and `run_pipeline(input_path=run_dir/input/, output_dir=run_dir, run_id=run_id)` is scheduled as a background task via `asyncio.to_thread`

#### Scenario: No _start_migration_background or _write_event in route module
- **WHEN** the migrations route module is imported
- **THEN** neither `_start_migration_background` nor `_write_event` is defined in it; all pipeline execution is delegated to `run_pipeline()`

#### Scenario: Upload an invalid file type
- **GIVEN** a file named `report.pdf`
- **WHEN** `POST /api/migrations` is called with that file
- **THEN** the server responds with `422 Unprocessable Entity` and an error message indicating only `.twb` and `.twbx` files are accepted

### Requirement: List migration runs
The system SHALL list all migration runs by scanning subdirectories under the output root.

#### Scenario: List runs with completed migrations
- **GIVEN** the output root contains directories `run-abc/` and `run-def/` each containing `semantic_graph.json`
- **WHEN** `GET /api/migrations` is called
- **THEN** the server responds with `200 OK` and a JSON array of run summaries including `id`, `status`, and `created_at` (from directory mtime)

#### Scenario: Empty output root
- **GIVEN** the output root is an empty directory
- **WHEN** `GET /api/migrations` is called
- **THEN** the server responds with `200 OK` and an empty JSON array `[]`

### Requirement: Get migration artifacts
The system SHALL serve individual artifacts from a migration run's output directory.

#### Scenario: Get semantic graph JSON
- **GIVEN** a completed run with id `run-abc` containing `semantic_graph.json`
- **WHEN** `GET /api/migrations/run-abc/graph` is called
- **THEN** the server responds with `200 OK` and the parsed JSON content of `semantic_graph.json`

#### Scenario: Get enriched semantic model
- **GIVEN** a completed run with id `run-abc` containing `normalized_semantic_model.json`
- **WHEN** `GET /api/migrations/run-abc/model` is called
- **THEN** the server responds with `200 OK` and the parsed JSON content

#### Scenario: Get LookML files
- **GIVEN** a completed run with id `run-abc` containing `lookml/views/orders.view.lkml`
- **WHEN** `GET /api/migrations/run-abc/lookml` is called
- **THEN** the server responds with `200 OK` and a JSON object mapping file paths to content strings

#### Scenario: Get reports
- **GIVEN** a completed run with id `run-abc` containing `reports/decision_log.md`
- **WHEN** `GET /api/migrations/run-abc/reports` is called
- **THEN** the server responds with `200 OK` and a JSON object mapping report filenames to their content

#### Scenario: Get reasoning log
- **GIVEN** a completed run with id `run-abc` whose state includes a reasoning log
- **WHEN** `GET /api/migrations/run-abc/reasoning` is called
- **THEN** the server responds with `200 OK` and a JSON array of reasoning records

#### Scenario: Artifact not found
- **GIVEN** no run directory exists for id `run-zzz`
- **WHEN** `GET /api/migrations/run-zzz/graph` is called
- **THEN** the server responds with `404 Not Found`

### Requirement: Edit field classification
The system SHALL allow updating a field's classification in the enriched model via `PUT /api/migrations/{id}/fields/{field_name}`.

#### Scenario: Update a field's LookML type
- **GIVEN** a completed run with id `run-abc` and a field `profit_ratio` with `lookml_type: "measure"` in the normalized model
- **WHEN** `PUT /api/migrations/run-abc/fields/profit_ratio` is called with `{"lookml_type": "dimension"}`
- **THEN** the server responds with `200 OK` and the `normalized_semantic_model.json` file on disk is updated with the new classification for that field

#### Scenario: Edit a non-existent field
- **GIVEN** a completed run with id `run-abc`
- **WHEN** `PUT /api/migrations/run-abc/fields/nonexistent_field` is called
- **THEN** the server responds with `404 Not Found`

### Requirement: Submit human decisions
The system SHALL accept human decision responses via `POST /api/migrations/{id}/decisions` and resume the paused pipeline.

#### Scenario: Submit a decision for a paused run
- **GIVEN** a migration run `run-abc` paused at the decide phase with a pending decision for field `profit_ratio`
- **WHEN** `POST /api/migrations/run-abc/decisions` is called with `{"field": "profit_ratio", "decision": "measure", "reason": "User confirmed"}`
- **THEN** the server responds with `200 OK` and the pipeline resumes from the decide phase
