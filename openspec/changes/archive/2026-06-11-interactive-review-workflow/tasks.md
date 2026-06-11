## 1. Field Override Schema & Persistence

- [x] 1.1 Write tests for `FieldOverrideEntry` schema — validate field, view, lookml, accepted_at fields (`tests/unit/test_field_overrides.py`)
- [x] 1.2 Implement `FieldOverrideEntry` Pydantic model (`src/tableau_migrate/review/schemas.py`)
- [x] 1.3 Write tests for `save_override()` — first write creates file, same-field replaces, different-field appends
- [x] 1.4 Implement `save_override(run_dir, entry)` (`src/tableau_migrate/review/overrides.py`)
- [x] 1.5 Write tests for `load_overrides(run_dir)` — missing file returns empty list, valid file returns entries
- [x] 1.6 Implement `load_overrides(run_dir)` (`src/tableau_migrate/review/overrides.py`)

## 2. Apply Overrides (LookML Patching)

- [x] 2.1 Write tests for `apply_overrides()` — single field replaced, other fields unchanged, missing overrides file is no-op (`tests/unit/test_apply_overrides.py`)
- [x] 2.2 Implement `apply_overrides(run_dir)` with regex-based field block replacement (`src/tableau_migrate/review/overrides.py`)
- [x] 2.3 Write tests for edge cases — field block at start/end of file, field with nested braces in SQL, multiple fields overridden in same file

## 3. Review Summary

- [x] 3.1 Write tests for `build_review_summary(run_dir)` — counts total/auto/review fields from `normalized_semantic_model.json` (`tests/unit/test_review_summary.py`)
- [x] 3.2 Implement `build_review_summary(run_dir)` (`src/tableau_migrate/review/summary.py`)
- [x] 3.3 Write tests for `review_summary` in pipeline done event — verify event payload includes summary when flagged fields exist
- [x] 3.4 Extend `run_pipeline()` to include `review_summary` in the done event written to `events.jsonl` (`src/tableau_migrate/pipeline.py`)

## 4. API Routes

- [x] 4.1 Write tests for `GET /api/migrations/{id}/review-summary` — 200 with summary, 404 for missing run (`tests/unit/test_review_routes.py`)
- [x] 4.2 Implement review-summary route (`src/tableau_migrate/api/routes/review.py`)
- [x] 4.3 Write tests for `GET /api/migrations/{id}/fields/{name}/context` — 200 with field context including current LookML, 404 for missing field
- [x] 4.4 Implement field-context route (`src/tableau_migrate/api/routes/review.py`)
- [x] 4.5 Write tests for `PUT /api/migrations/{id}/fields/{name}/accept` — 200 stores override, replaces existing
- [x] 4.6 Implement accept route (`src/tableau_migrate/api/routes/review.py`)
- [x] 4.7 Write tests for `POST /api/migrations/{id}/apply-overrides` — 200 patches files, 200 no-op for empty overrides
- [x] 4.8 Implement apply-overrides route (`src/tableau_migrate/api/routes/review.py`)
- [x] 4.9 Register review router in `create_app()` (`src/tableau_migrate/api/server.py`)

## 5. Frontend: API Layer & Hook

- [x] 5.1 Add review API wrappers to `lib/api.ts` — `getReviewSummary`, `getFieldContext`, `acceptField`, `applyOverrides`
- [x] 5.2 Create `useFieldReview` hook (`hooks/useFieldReview.ts`) — manages field selection, accept calls, loading/error states

## 6. Frontend: Monitor Page Extension

- [x] 6.1 Extend `useMigrationStream` to parse `review_summary` from the done event (`hooks/useMigrationStream.ts`)
- [x] 6.2 Update monitor page to show review summary and "Review" link when `review_summary.needs_review > 0` (`app/migrate/[id]/page.tsx`)

## 7. Frontend: Review Page & Components

- [x] 7.1 Create `ReviewSidebar` component — field list with name, confidence, pending/done status (`components/review/ReviewSidebar.tsx`)
- [x] 7.2 Create `FieldContext` component — displays original name, formula, SQL, confidence, reasoning (`components/review/FieldContext.tsx`)
- [x] 7.3 Install CodeMirror 6 and create `LookMLEditor` component with syntax highlighting (`components/review/LookMLEditor.tsx`)
- [x] 7.4 Create `ReviewActions` component — Accept, Skip, Apply Overrides buttons (`components/review/ReviewActions.tsx`)
- [x] 7.5 Create review page (`app/migrate/[id]/review/page.tsx`) — wires sidebar, context, editor, and actions together

## 8. Integration Verification

- [x] 8.1 Write integration test: accept override → apply-overrides → verify .lkml patched (`tests/integration/test_review_flow.py`)
- [x] 8.2 Manual E2E smoke test: verified with Playwright against live run e7362df2 — review page, accept, pending banner, ✎ Edited badge on explore page, apply overrides
