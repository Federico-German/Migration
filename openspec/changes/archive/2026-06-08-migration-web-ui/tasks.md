## 1. Project Setup & Dependencies

- [x] 1.1 Add `fastapi`, `uvicorn[standard]`, `python-multipart` to `pyproject.toml` dependencies
- [x] 1.2 Scaffold Next.js project in `ui/` with TypeScript, TailwindCSS, App Router (`npx create-next-app@latest ui --typescript --tailwind --app --eslint`)
- [x] 1.3 Install frontend dependencies: `@xyflow/react`, `elkjs`, `lucide-react`, `shadcn/ui` init, `react-markdown`, `remark-gfm`
- [x] 1.4 Configure Next.js proxy: `next.config.ts` rewrites `/api/**` and `/ws/**` to `http://localhost:8000` during dev
- [x] 1.5 Add Makefile targets: `make serve` (FastAPI + static), `make ui-dev` (Next.js dev server), `make ui-build` (Next.js static export)

## 2. FastAPI Server Foundation (`src/tableau_migrate/api/`)

- [x] 2.1 Write tests for `create_app()` factory: returns FastAPI instance, CORS configured, output_root stored — `tests/unit/test_api_server.py`
- [x] 2.2 Implement `create_app(output_root)` in `src/tableau_migrate/api/server.py` — app factory with CORS middleware
- [x] 2.3 Write tests for `GET /api/migrations` — list runs by scanning output root subdirs — `tests/unit/test_api_migrations.py`
- [x] 2.4 Implement `GET /api/migrations` route in `src/tableau_migrate/api/routes/migrations.py` — scan dirs, return run summaries with id, status, created_at
- [x] 2.5 Write tests for `POST /api/migrations` — upload .twb file, validate extension, save to output dir, return run id — `tests/unit/test_api_migrations.py`
- [x] 2.6 Implement `POST /api/migrations` — accept multipart upload, spawn background LangGraph task, return 201 with run id

## 3. Artifact Retrieval Endpoints

- [x] 3.1 Write tests for `GET /api/migrations/{id}/graph` — returns semantic_graph.json content, 404 on missing — `tests/unit/test_api_artifacts.py`
- [x] 3.2 Implement `GET /api/migrations/{id}/graph` in `src/tableau_migrate/api/routes/artifacts.py`
- [x] 3.3 Write tests for `GET /api/migrations/{id}/model` — returns normalized_semantic_model.json
- [x] 3.4 Implement `GET /api/migrations/{id}/model`
- [x] 3.5 Write tests for `GET /api/migrations/{id}/lookml` — returns dict of filename→content for all .lkml files
- [x] 3.6 Implement `GET /api/migrations/{id}/lookml`
- [x] 3.7 Write tests for `GET /api/migrations/{id}/reports` — returns dict of report filename→content
- [x] 3.8 Implement `GET /api/migrations/{id}/reports`
- [x] 3.9 Write tests for `GET /api/migrations/{id}/reasoning` — returns reasoning log JSON array
- [x] 3.10 Implement `GET /api/migrations/{id}/reasoning`

## 4. Field Edit Endpoint

- [x] 4.1 Write tests for `PUT /api/migrations/{id}/fields/{field_name}` — updates lookml_type in normalized model JSON, 404 on missing field — `tests/unit/test_api_fields.py`
- [x] 4.2 Implement `PUT /api/migrations/{id}/fields/{field_name}` in `src/tableau_migrate/api/routes/fields.py` — read JSON, find field, update, write back

## 5. WebSocket Streaming

- [x] 5.1 Write tests for the streaming bridge — mock LangGraph astream, verify WS messages are emitted per phase — `tests/unit/test_api_streaming.py`
- [x] 5.2 Implement streaming bridge in `src/tableau_migrate/api/streaming.py` — async generator wrapping `graph.astream()`, yields formatted events
- [x] 5.3 Implement WebSocket endpoint `/ws/migrate/{id}` in `src/tableau_migrate/api/routes/ws.py` — connects bridge to WS

## 6. Human Decision Endpoint

- [x] 6.1 Write tests for `POST /api/migrations/{id}/decisions` — accepts decision payload, resumes pipeline — `tests/unit/test_api_decisions.py`
- [x] 6.2 Implement `POST /api/migrations/{id}/decisions` in `src/tableau_migrate/api/routes/decisions.py`

## 7. CLI Serve Command

- [x] 7.1 Write tests for `tableau-migrate serve` subcommand — validates output-dir exists, starts uvicorn — `tests/unit/test_cli_serve.py`
- [x] 7.2 Implement `serve` command in `src/tableau_migrate/cli.py` — new Typer subcommand calling `uvicorn.run(create_app(...))`

## 8. Frontend: Dashboard Page (`ui/app/page.tsx`)

- [x] 8.1 Create API client module `ui/lib/api.ts` — typed fetch wrappers for all REST endpoints
- [x] 8.2 Create `useMigration` hook in `ui/hooks/useMigration.ts` — fetches run list and individual run data
- [x] 8.3 Implement dashboard page `ui/app/page.tsx` — list runs as cards with status badges, upload form, navigation to detail pages
- [x] 8.4 Create upload dialog component `ui/components/dashboard/UploadDialog.tsx` — file picker (.twb/.twbx only), mode selector, start button

## 9. Frontend: Live Migration Monitor (`ui/app/migrate/[id]/page.tsx`)

- [x] 9.1 Create `useMigrationStream` WebSocket hook in `ui/hooks/useMigrationStream.ts` — connects to `/ws/migrate/{id}`, returns phase status, logs, pending decisions; handles reconnection with exponential backoff
- [x] 9.2 Create `PipelineProgress` component in `ui/components/pipeline/PipelineProgress.tsx` — horizontal bar with phase nodes showing complete/running/pending status
- [x] 9.3 Create `LiveLog` component in `ui/components/pipeline/LiveLog.tsx` — scrollable log panel with auto-scroll and pause-on-manual-scroll
- [x] 9.4 Create `DecisionCard` component in `ui/components/pipeline/DecisionCard.tsx` — shows field name, suggested classification, confidence, reasoning; accept/override/reject actions
- [x] 9.5 Assemble monitor page `ui/app/migrate/[id]/page.tsx` — wires PipelineProgress, LiveLog, DecisionCard to the WS hook; shows completion banner with link to explorer

## 10. Frontend: Semantic Graph Visualization

- [x] 10.1 Create graph data transformer `ui/lib/graphTransform.ts` — converts `semantic_graph.json` format to React Flow nodes/edges with ELK layout positions
- [x] 10.2 Create custom node components in `ui/components/graph/nodes/` — WorkbookNode, DatasourceNode, FieldNode, WorksheetNode, DashboardNode, HierarchyNode — each with type-specific styling and confidence color coding
- [x] 10.3 Create custom edge components in `ui/components/graph/edges/` — styled by edge type (solid for containment, dashed for usage, dotted for dependency)
- [x] 10.4 Create `GraphControls` component in `ui/components/graph/GraphControls.tsx` — node type filter toggles, edge type filter dropdown, layout mode selector, search input
- [x] 10.5 Create `DetailPanel` component in `ui/components/graph/DetailPanel.tsx` — slide-out panel showing full node metadata on click; for field nodes: includes LookML type dropdown with save/cancel for in-place edit
- [x] 10.6 Create `useGraphData` hook in `ui/components/graph/useGraphData.ts` — fetches graph + enriched model, merges confidence/type data onto graph nodes
- [x] 10.7 Assemble `SemanticGraph` component in `ui/components/graph/SemanticGraph.tsx` — React Flow canvas with minimap, controls, custom nodes/edges, filters, search, detail panel
- [x] 10.8 Create full-page graph route `ui/app/explore/[id]/graph/page.tsx`

## 11. Frontend: Migration Explorer

- [x] 11.1 Create tabbed layout `ui/app/explore/[id]/page.tsx` — tabs for Graph, Fields, LookML, Reports, Reasoning, Diff; Graph tab active by default
- [x] 11.2 Create `FieldTable` component in `ui/components/fields/FieldTable.tsx` — sortable columns (name, type, confidence, risk), filter by type and needs-review flag
- [x] 11.3 Create `FieldEditor` component in `ui/components/fields/FieldEditor.tsx` — expandable row detail with all metadata; LookML type dropdown with save
- [x] 11.4 Create `CodePreview` component in `ui/components/lookml/CodePreview.tsx` — file selector sidebar + syntax-highlighted LookML content (using Shiki or Prism)
- [x] 11.5 Create `ReportsViewer` component in `ui/components/explorer/ReportsViewer.tsx` — report selector + markdown rendered as HTML, CSV rendered as table
- [x] 11.6 Create `ReasoningInspector` component in `ui/components/explorer/ReasoningInspector.tsx` — list of reasoning records; expandable to show full chain, alternatives, confidence, token usage
- [x] 11.7 Create `MigrationDiff` component in `ui/components/diff/MigrationDiff.tsx` — datasource selector, side-by-side Tableau fields vs LookML output, hover-highlight linked fields
- [x] 11.8 Create diff page route `ui/app/explore/[id]/diff/page.tsx`

## 12. Integration & Polish

- [x] 12.1 Write integration test: start FastAPI server, upload a fixture `.twb`, verify WS stream emits all phases, verify all artifact endpoints return valid data — `tests/integration/test_api_e2e.py`
- [x] 12.2 Configure Next.js to build standalone; UI runs as separate process proxied to FastAPI
- [x] 12.3 Add `--open` flag to `serve` command — opens default browser on startup
- [x] 12.4 Update `README.md` with UI usage section: `make ui-build && tableau-migrate serve --output-dir ./output`
