## Context

The dashboard lists migration runs using raw UUID run IDs as the primary label. Each card shows only the ID, status, date, and field count — no human-readable workbook name. The app header says "tableau-migrate" (the Python package name). The Explorer tabs order and label choices don't reflect how users navigate: Fields is more commonly accessed than the Graph, "Reports" is an unclear name for debugging output, and "Diff" doesn't communicate that it shows the field mapping from Tableau to LookML.

The workbook name is already extracted during ingest (stored in `WorkbookInventory.workbook_name`) and persists in `semantic_graph.json` and `normalized_semantic_model.json` — but it is never surfaced in the API list response.

## Goals / Non-Goals

**Goals:**
- Expose `workbook_name` in `GET /api/migrations` list response (additive field).
- Show workbook name as the primary label in dashboard run cards, monitor header, and explorer header; demote run ID to secondary/subtitle.
- Rename app header from "tableau-migrate" to "Migration Tool".
- Reorder Explorer tabs: Fields → Graph → LookML → Debugging (was Reports) → Mapping (was Diff) → Reasoning.

**Non-Goals:**
- Changing run ID format, URL structure, or file storage layout.
- Modifying backend pipeline logic.
- Renaming the Python package or CLI binary.
- Persisting a separate metadata sidecar file (use existing output artifacts).

## Decisions

### Decision 1: Source of workbook_name in `_run_summary()`

**Options considered:**
- A) Read `workbook_name` from the input folder filename (e.g., `input/*.twb` stem).
- B) Read from `normalized_semantic_model.json` → top-level field.
- C) Read from the first file in `input/` directory (stem of uploaded filename).

**Chosen: A + C combined** — scan `{run_dir}/input/` for a `.twb` or `.twbx` file and return its stem as `workbook_name`. This is always present immediately after upload (before the pipeline completes), so the dashboard card shows the name even for in-progress runs. No JSON parsing needed — purely filesystem-based, fast and safe to call on every list request.

Fallback: if no `.twb`/`.twbx` is found (datasource-only run), fall back to the stem of whatever file is in `input/`. If `input/` is empty or missing, return `None` and the UI falls back to displaying the run ID.

### Decision 2: Frontend fallback when `workbook_name` is None

The `RunSummary` TypeScript type gains an optional `workbook_name?: string`. Components display `workbook_name` if present, otherwise fall back to the run ID (current behavior). This ensures backward compatibility with older runs that lack the field.

### Decision 3: Tab order in Explorer

New order: **Fields** (default), **Graph**, **LookML**, **Debugging**, **Mapping**, **Reasoning**. The `defaultValue` of the `<Tabs>` component changes from `"graph"` to `"fields"`.

## Risks / Trade-offs

- **Input folder scan is O(n) per run at list time** → Mitigation: The input folder typically contains 1–2 files; the scan is cheap. For large deployments a metadata file could be added later without breaking this interface.
- **Workbook name not available for runs uploaded before this change** → Mitigation: Frontend gracefully falls back to run ID.
- **Tab rename ("Reports" → "Debugging") changes the `value` string used as the URL hash or query param** → Mitigation: Tab values are internal component state, not URL-persisted in the current implementation, so no URLs break.

## Migration Plan

1. Update `_run_summary()` in `src/tableau_migrate/api/routes/migrations.py` to include `workbook_name`.
2. Update `RunSummary` TypeScript type in the UI hooks/types to add `workbook_name?: string`.
3. Update `RunCard` in `ui/app/page.tsx` to display `workbook_name` as card title with ID below.
4. Update `ui/app/migrate/[id]/page.tsx` header to show workbook name; hook fetches it via `useMigration` or list API.
5. Update `ui/app/explore/[id]/page.tsx` header and tab definitions.
6. Update app header `<h1>` in `ui/app/page.tsx` to "Migration Tool".
7. No database migrations or deployment coordination required.

## Open Questions

- Should the monitor page (`/migrate/[id]`) fetch workbook name via the list endpoint on mount, or should `GET /api/migrations/{id}` (a new single-run endpoint) be introduced? → Use the existing list endpoint (or the model endpoint which already returns workbook data) to avoid a new route for this POC.
