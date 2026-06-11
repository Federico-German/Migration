## Why

The current UI uses internal technical identifiers (raw `run_id` UUIDs) as the primary way to label migration runs, and the app branding says "tableau-migrate" (the technical package name). Tab labels in the explorer also don't match how users think about the information. These are usability gaps that make the tool harder to scan and navigate.

## What Changes

- Rename the app display name from **"tableau-migrate"** to **"Migration Tool"** in all UI headers and titles.
- On the **Dashboard**, replace the raw run UUID as the card title with the **workbook name** (derived from the uploaded `.twb`/`.twbx` filename), with the run ID shown smaller as a secondary identifier.
- On the **Migration monitor** (`/migrate/[id]`) page header, show workbook name prominently with run ID as a subtitle.
- On the **Explorer** (`/explore/[id]`) page header, same treatment as monitor.
- In the **Explorer tabs**, reorder and rename:
  - **Fields** tab moves before **Graph** (new first tab)
  - **Reports** tab renamed to **Debugging**
  - **Diff** tab renamed to **Mapping**

## Capabilities

### New Capabilities

- `workbook-name-in-run-summary`: Expose workbook name in the `/api/migrations` list response and per-run API so the frontend can display it as a human-readable label.
- `ui-branding-and-tab-labels`: Update the frontend to use the new app name, show workbook name on cards/headers, and apply the new tab order and labels.

### Modified Capabilities

*(none — no existing spec-level behavior changes)*

## Impact

- **Backend**: `_run_summary()` in `api/routes/migrations.py` needs to read and include `workbook_name` from the run's stored output (e.g., from `semantic_graph.json` or a lightweight metadata file written at ingest time).
- **Frontend**: `app/page.tsx` (dashboard card), `app/migrate/[id]/page.tsx` (monitor header), `app/explore/[id]/page.tsx` (explorer header + tab order/labels).
- **API contract**: `RunSummary` shape gains an optional `workbook_name` field (additive, non-breaking).

## Non-goals

- No changes to the URL structure or run ID format.
- No changes to backend pipeline logic or LookML generation.
- No renaming of the Python package or CLI command name.
