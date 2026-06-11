## 1. Backend — Expose workbook_name in run summary

- [x] 1.1 Write unit tests for `_run_summary()` in `tests/unit/test_migrations_routes.py` asserting `workbook_name` is returned when `input/*.twbx` exists, is `null` when no workbook file is present, and is `null` when `input/` is missing
- [x] 1.2 Update `_run_summary()` in `src/tableau_migrate/api/routes/migrations.py` to scan `{run_dir}/input/` for the first `.twb`/`.twbx` file and include its stem as `workbook_name` (or `None` on fallback)

## 2. Frontend — TypeScript type update

- [x] 2.1 Add `workbook_name?: string | null` to the `RunSummary` type in `ui/hooks/useMigration.ts` (or wherever the type is defined)

## 3. Dashboard — Branding and run card display

- [x] 3.1 Change the `<h1>` text in `ui/app/page.tsx` from `"tableau-migrate"` to `"Migration Tool"`
- [x] 3.2 Update `RunCard` in `ui/app/page.tsx` to show `workbook_name` as the primary card title (bold/base size) and the run ID below it in a smaller muted font; fall back to run ID as title when `workbook_name` is null

## 4. Monitor page — Header with workbook name

- [x] 4.1 Update `ui/app/migrate/[id]/page.tsx` to fetch the run's `workbook_name` from the migrations list on mount (or derive it from the existing stream data if available)
- [x] 4.2 Update the page header `<h1>` to display `workbook_name` (with run ID as subtitle in muted/smaller text); fall back to run ID if `workbook_name` is null

## 5. Explorer page — Header with workbook name and tab changes

- [x] 5.1 Update `ui/app/explore/[id]/page.tsx` header `<h1>` to display `workbook_name` (from model or list API) with run ID as subtitle; fall back to run ID
- [x] 5.2 Reorder the `<TabsTrigger>` list to: Fields → Graph → LookML → Debugging → Mapping → Reasoning and change `defaultValue` from `"graph"` to `"fields"`
- [x] 5.3 Rename the "Reports" `TabsTrigger` label to "Debugging" (keep `value="reports"` or update `value` consistently with the `TabsContent`)
- [x] 5.4 Rename the "Diff" `TabsTrigger` label to "Mapping" (keep `value="diff"` or update `value` consistently with the `TabsContent`)
