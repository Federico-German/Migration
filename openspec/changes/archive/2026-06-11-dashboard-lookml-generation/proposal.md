## Why

The migration pipeline currently generates LookML views, explores, and model files — but no dashboards. Tableau workbooks contain dashboard definitions that map worksheets to visual elements with specific chart types. Without `.dashboard.lkml` output, users must manually recreate all dashboard layouts in Looker, which is tedious and error-prone. Adding deterministic dashboard generation completes the migration output and significantly reduces post-migration effort.

## What Changes

- Extract Tableau **mark type** (Bar, Pie, Area, Line, etc.) from `<mark class="...">` elements during worksheet inventory extraction
- Add a **mark type → Looker visualization type** mapping (e.g., `Bar` → `looker_bar`, `Pie` → `looker_pie`)
- Generate `.dashboard.lkml` files with one element per worksheet, referencing the correct explore, visualization type, and field list
- Write dashboard files to `output/lookml/dashboards/` alongside existing `views/` and `models/`
- Resolve worksheet field references to normalized LookML field names in dashboard elements

## Non-goals

- **Filter/listener mapping**: Tableau filter actions → Looker `listen:` blocks are deferred to a future change
- **Spatial layout**: Proportional grid positioning from Tableau zone coordinates is deferred; elements are emitted sequentially
- **LLM involvement**: Dashboard generation is fully deterministic — no LLM calls needed

## Capabilities

### New Capabilities
- `dashboard-lookml-rendering`: Rendering Tableau dashboards as `.dashboard.lkml` files with mark type mapping, worksheet-to-element conversion, and field list resolution

### Modified Capabilities
- `workbook-inventory`: Worksheet extraction must additionally capture the `mark_type` from `<mark class="...">` elements
- `lookml-generation`: Output structure expands to include a `dashboards/` folder; model file adds `include: "/dashboards/*.dashboard.lkml"`

## Impact

- **Models**: `WorksheetInventory` gains `mark_type` field; `NormalizedWorksheet` gains `mark_type` field
- **Extraction**: `_extract_worksheets()` in `inventory/extractor.py` reads `<mark class=...>` attribute
- **Normalization**: `_normalize_worksheets()` passes `mark_type` through
- **New module**: `lookml/dashboard.py` — mark type mapping + `render_dashboard()` function
- **Writer**: `lookml/writer.py` creates `dashboards/` dir and writes `.dashboard.lkml` files
- **Tests**: New unit tests for mark type extraction, mapping, rendering, and writer integration
