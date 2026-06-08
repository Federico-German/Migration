## Why

tableau-migrate is CLI-only. Users upload a `.twb`/`.twbx`, wait for the pipeline to finish, then inspect flat files on disk. There is no way to visualize the semantic graph interactively, monitor the agent pipeline in real time, or make human-in-the-loop decisions without editing files manually. A web UI makes the tool accessible to non-CLI users, makes the semantic graph explorable, and turns assisted-mode decisions into a first-class interactive experience.

## What Changes

- **New FastAPI backend** (`src/tableau_migrate/api/`) wrapping the existing LangGraph pipeline with REST endpoints and WebSocket streaming.
- **New Next.js + React frontend** (`ui/`) providing:
  - A migration dashboard to upload workbooks, configure runs, and list past migrations.
  - A live migration monitor that streams agent phase progress and logs via WebSocket, and presents human-in-the-loop decision cards in assisted mode.
  - A post-run explorer with tabs for field browsing, LookML preview, reports, reasoning inspection, and before/after diff.
  - An interactive semantic graph visualization (React Flow + ELK layout) with filtering, search, click-to-inspect, multiple layout modes, and in-place field classification editing.
- **In-place edit of enriched model**: field classification changes from the graph UI write back to the `normalized_semantic_model.json` on disk (no pipeline re-trigger).
- **New CLI entry point** (`tableau-migrate serve`) to start the FastAPI + UI server locally.
- **Monorepo layout**: frontend lives in `ui/` alongside the existing Python source.

## Non-goals

- **Authentication / multi-tenancy** — this is a single-user local tool.
- **Database or new persistence layer** — the API reads directly from output directories on disk.
- **Pipeline re-trigger on edit** — edits update the enriched model JSON only; users re-run `migrate` manually if they want regenerated LookML.
- **Deployment to cloud** — the server runs on localhost.

## Capabilities

### New Capabilities
- `api-server`: FastAPI server exposing migration CRUD, artifact retrieval, and WebSocket streaming of the LangGraph pipeline.
- `migration-dashboard`: Web dashboard to upload workbooks, configure migration settings, start runs, and list past migrations.
- `live-migration-monitor`: Real-time pipeline monitor streaming phase progress, logs, and HITL decision cards via WebSocket.
- `semantic-graph-viz`: Interactive React Flow visualization of the semantic graph with filtering, layout modes, click-to-inspect detail panel, search, and in-place classification editing.
- `migration-explorer`: Tabbed post-run explorer with field browser, LookML code preview, reports viewer, reasoning inspector, and Tableau-to-LookML diff view.

### Modified Capabilities
- `cli`: New `serve` subcommand to start the FastAPI + UI dev server.

## Impact

- **New dependencies**: `fastapi`, `uvicorn`, `python-multipart` (Python); `next`, `react`, `reactflow`, `@xyflow/react`, `elkjs`, `tailwindcss`, `shadcn/ui`, `lucide-react` (JS).
- **New directory**: `ui/` (Next.js project), `src/tableau_migrate/api/` (FastAPI routes).
- **Affected code**: `cli.py` (new `serve` command), `pyproject.toml` (new deps), `Makefile` (new targets).
- **Existing specs touched**: `cli` (new subcommand), `semantic-model` and `migration-reporting` (read by API but not modified).
