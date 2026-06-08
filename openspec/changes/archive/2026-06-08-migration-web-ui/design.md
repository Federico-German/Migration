## Context

tableau-migrate is a CLI tool that runs a LangGraph pipeline (ingest → analyze → decide → generate → validate) and writes artifacts to an output directory. All interaction happens through `typer` commands, and results are consumed by reading files on disk. There is no programmatic API, no real-time feedback during runs, and no visual representation of the semantic graph.

The existing architecture produces all the data a UI needs — `semantic_graph.json`, `normalized_semantic_model.json`, `inventory.json`, LookML files, reports, reasoning logs — but there is no serving layer to expose them.

The LangGraph `graph.invoke()` call is synchronous and blocking. LangGraph supports `graph.astream()` for async streaming of per-node state updates, which is the natural integration point for live progress.

## Goals / Non-Goals

**Goals:**
- Expose existing pipeline and artifacts via a FastAPI REST + WebSocket API
- Provide a Next.js frontend for uploading workbooks, monitoring runs, exploring results, and visualizing the semantic graph
- Stream LangGraph phase transitions and logs to the browser in real time
- Enable in-place editing of field classifications in the enriched model JSON
- Keep the backend a thin wrapper — no new business logic, no data duplication

**Non-Goals:**
- Authentication, authorization, multi-user support
- New persistence layer (database) — read from output dirs
- Re-triggering pipeline phases on edit
- Cloud deployment, containerization
- Modifying the existing LangGraph pipeline logic

## Decisions

### D1: FastAPI as the API layer

**Choice**: FastAPI with uvicorn, mounted alongside the existing package.

**Why over alternatives**:
- *Flask*: No native async/WebSocket support. Would need flask-socketio, adds complexity.
- *Django*: Far too heavy for a single-user local tool with no ORM needs.
- *Starlette*: FastAPI is Starlette + Pydantic, and our models are already Pydantic. Free serialization.

FastAPI's native WebSocket support and Pydantic integration make it the natural fit. The API layer lives in `src/tableau_migrate/api/` and imports from existing modules — no code duplication.

### D2: WebSocket streaming via LangGraph astream

**Choice**: Use `graph.astream()` in a background task, push state deltas to a connected WebSocket.

```
Browser ◄──── WebSocket ────► FastAPI ────► LangGraph astream()
                                │
                                ├─ { phase: "ingest", status: "running" }
                                ├─ { phase: "ingest", status: "complete", summary: {...} }
                                ├─ { phase: "analyze", status: "running" }
                                ├─ { type: "log", message: "..." }
                                └─ { phase: "decide", status: "waiting_human", decisions: [...] }
```

The streaming bridge is a single async function that wraps `astream()` and formats events. Each migration run gets a unique ID; the WebSocket endpoint is `/ws/migrate/{run_id}`.

**Why not SSE**: WebSocket is bidirectional — we need it for HITL decision submission during a running pipeline. SSE would require a separate POST endpoint and more complex client coordination.

### D3: React Flow + ELK for graph visualization

**Choice**: `@xyflow/react` (React Flow v12) with `elkjs` for layout computation.

**Why over alternatives**:
- *D3 force*: Maximum control but enormous boilerplate for pan/zoom/minimap/interactions. React Flow provides all of this out of the box.
- *Cytoscape.js*: Not React-native; wrapper libs (`react-cytoscapejs`) are thin and feel foreign in a React codebase.
- *Sigma.js*: WebGL-optimized for 10k+ nodes. Our graphs are typically 50–200 nodes. Overkill and harder to style.

ELK handles hierarchical/layered layouts natively, which matches our graph structure (workbook → dashboards → worksheets → datasources → fields). Force-directed layout is available as a secondary option via `d3-force` within React Flow.

Custom node components per type:
```
┌─────────────────────┐
│  WorkbookNode       │  ← blue header
│  DatasourceNode     │  ← compound/group node containing FieldNodes
│  FieldNode          │  ← color-coded by confidence (green/yellow/red)
│  WorksheetNode      │  ← connects to fields via dashed edges
│  HierarchyNode      │  ← small badge node
│  DashboardNode      │  ← contains worksheet references
└─────────────────────┘
```

### D4: Next.js frontend in `ui/` directory

**Choice**: Next.js 15 (App Router) with TailwindCSS + shadcn/ui.

Monorepo layout:
```
bi-nomad2/
├── src/tableau_migrate/
│   └── api/                     ← FastAPI server
│       ├── server.py            ← app factory, CORS, static mount
│       ├── routes/
│       │   ├── migrations.py    ← upload, list, get artifacts
│       │   ├── graph.py         ← semantic graph JSON
│       │   ├── fields.py        ← field CRUD (read + edit classification)
│       │   └── ws.py            ← WebSocket streaming
│       └── streaming.py         ← astream → WS bridge
├── ui/                          ← Next.js frontend
│   ├── app/                     ← App Router pages
│   ├── components/              ← React components
│   ├── hooks/                   ← Custom hooks (WS, data fetching)
│   ├── lib/                     ← API client, utils
│   └── package.json
├── pyproject.toml               ← adds fastapi, uvicorn deps
└── Makefile                     ← `make serve` starts both
```

The FastAPI server serves the Next.js static export in production (`next build && next export`). During development, Next.js dev server proxies API calls to FastAPI.

### D5: Output directory as data store

**Choice**: The API reads/writes directly from output directories on the filesystem.

```
GET /api/migrations              → scans a configured runs directory for subdirs
GET /api/migrations/{id}/graph   → reads {output_dir}/semantic_graph.json
PUT /api/migrations/{id}/fields  → patches normalized_semantic_model.json in-place
```

A migration "run" is identified by its output directory name. The API discovers runs by listing subdirectories under a configurable root (default: `./output/`). No SQLite index, no migration metadata DB.

**Trade-off**: No fast queries, no search across runs. Acceptable for single-user local tool.

### D6: Field edit writes to enriched model JSON only

**Choice**: When a user edits a field classification from the graph UI, the API updates the `normalized_semantic_model.json` file in the output directory. No pipeline re-trigger.

This is a deliberate simplicity choice. The enriched model is the source of truth for the explorer views. If the user wants regenerated LookML, they re-run `migrate`.

### D7: `tableau-migrate serve` CLI command

**Choice**: New Typer subcommand that starts uvicorn with the FastAPI app.

```bash
tableau-migrate serve --port 8000 --output-dir ./output
```

This fits the existing CLI pattern and avoids a separate entry point.

## Data Flow

```
┌──────────────────────────────────────────────────────────────────────┐
│                        Browser (Next.js)                             │
│                                                                      │
│  Upload .twb ──POST──►  /api/migrations                              │
│                              │                                       │
│                              ▼                                       │
│  Live Monitor ◄──WS──  /ws/migrate/{id}  ◄── astream() bridge       │
│                              │                                       │
│  Decision ───POST───►  /api/migrations/{id}/decisions                │
│    Card                      │                                       │
│                              ▼ (resumes graph)                       │
│                                                                      │
│  Explorer ◄──GET──  /api/migrations/{id}/graph                       │
│           ◄──GET──  /api/migrations/{id}/fields                      │
│           ◄──GET──  /api/migrations/{id}/lookml                      │
│           ◄──GET──  /api/migrations/{id}/reports                     │
│           ◄──GET──  /api/migrations/{id}/reasoning                   │
│                                                                      │
│  Edit ────PUT───►  /api/migrations/{id}/fields/{name}                │
│                         │                                            │
│                         ▼                                            │
│                    normalized_semantic_model.json (on disk)           │
└──────────────────────────────────────────────────────────────────────┘
```

## Risks / Trade-offs

- **LangGraph astream compatibility** → The existing `build_graph()` returns a compiled graph. `astream()` should work on compiled graphs, but we need to verify that `interrupt_before` (HITL) works correctly with async streaming. Mitigation: spike test early.
- **React Flow performance with large workbooks** → Workbooks with 200+ fields could create 250+ nodes. React Flow handles this fine, but ELK layout computation may take 1–2s. Mitigation: show loading state during layout; offer simplified view that collapses fields into a count badge.
- **Static export limitations** → Next.js static export (`output: 'export'`) cannot use server-side features (API routes, SSR). All data fetching must be client-side. This is fine since FastAPI is the real backend.
- **File system race conditions** → If a migration is running and writing files while the UI reads them, we could get partial reads. Mitigation: the API checks for a `.complete` marker file or catches JSON parse errors gracefully.
- **No hot-reload of output dirs** → The API discovers runs at request time (no file watcher). New runs appear on page refresh. Acceptable for local single-user use.

## Open Questions

- **Run root directory convention**: Should `tableau-migrate serve` default to `./output/` or require `--output-dir`? Leaning toward requiring it for explicitness.
- **WebSocket reconnection**: If the browser disconnects during a long run, should the WS endpoint support "replay from checkpoint"? Or just show current state on reconnect? Leaning toward current-state-only for simplicity.
