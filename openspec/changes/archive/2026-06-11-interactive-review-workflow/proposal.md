## Why

After the migration pipeline completes, fields flagged as `needs_human_review` today only offer a binary choice — exclude or include with a flag. There is no way for a consultant to see the auto-generated LookML, edit it, and save the corrected version back. The explore page shows field metadata but has no code editor. Consultants need a simple place to review and hand-edit LookML for flagged fields, then apply those edits to the generated output.

## What Changes

- **Add interactive review page** (`/migrate/{id}/review`): post-pipeline UI with a field sidebar listing flagged fields, a LookML code editor for each field, and accept/skip actions.
- **Add review API endpoints**: `GET .../review-summary`, `GET .../fields/{name}/context`, `PUT .../fields/{name}/accept`, `POST .../apply-overrides`.
- **Add field override persistence**: `field_overrides.json` stores accepted human LookML edits; `apply-overrides` patches `.lkml` files in place.
- **Extend pipeline completion event**: the `done` event includes a `review_summary` so the UI can show a "Review" entry point when flagged fields exist.

## Non-goals

- AI advisor or reviewer roles — LLM-assisted suggestions and review feedback will be layered in as a future enhancement.
- Changing the in-pipeline `DecisionEngine` or `DecisionCard` flow — those remain for real-time assisted-mode decisions during the pipeline run.
- Full LookML language server / autocomplete in the editor. Syntax highlighting is sufficient.
- Regenerate flow (re-running generate+validate with overrides) — deferred to future iteration.

## Capabilities

### New Capabilities
- `interactive-review-page`: Post-pipeline review page with field sidebar, LookML code editor, accept/skip per field, and apply-overrides to patch generated `.lkml` files.

### Modified Capabilities
- `api-server`: New endpoints for review-summary, field context, field accept, and apply-overrides.
- `live-migration-monitor`: Done event extended with `review_summary` payload; completion banner offers "Review" link when flagged fields exist.
- `migration-decisions`: Field override persistence via `field_overrides.json` consumed by apply-overrides.

## Impact

- **Backend** (`src/tableau_migrate/`):
  - New routes in `api/routes/review.py`: review-summary, field context, field accept, apply-overrides.
  - New module `src/tableau_migrate/review/overrides.py`: field override persistence and `.lkml` patching logic.
  - Extended `pipeline.py`: done event includes `review_summary`.
- **Frontend** (`ui/`):
  - New page: `app/migrate/[id]/review/page.tsx`.
  - New components: `ReviewSidebar`, `FieldContext`, `LookMLEditor`, `ReviewActions`.
  - New hook: `useFieldReview.ts`.
  - Extended `lib/api.ts` with new endpoint wrappers.
  - Extended monitor page: review entry point on completion.
- **Dependencies**: CodeMirror 6 for the LookML editor. No new Python dependencies.
- **Test surface**: Unit tests for field override persistence, apply-overrides patching, API routes, review summary builder.
