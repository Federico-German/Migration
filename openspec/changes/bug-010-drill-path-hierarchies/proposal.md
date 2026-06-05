## Why

Tableau workbooks define explicit field hierarchies via `<drill-paths>` inside each `<datasource>`. These hierarchies are first-class semantic objects that drive Looker's drill-down UX. Neither the inventory extractor, semantic normalizer, nor LookML renderer currently parse or emit them — they are silently discarded at every stage of the pipeline.

Two drill-paths from the real workbook are affected: `Location` (Region → State → City) and `Product` (Category → Sub-Category → Product Name). This is BUG-010 (P2 — Medium), persistent across all runs.

## What Changes

- **Extract** `<drill-paths>` from each datasource's XML into a new `DrillPathInventory` model on `DatasourceInventory`.
- **Normalize** drill-paths into `NormalizedHierarchy` objects on `NormalizedDatasource`, with field names converted to snake_case via the existing `normalize_identifier` machinery.
- **Render** each hierarchy as a `set:` block inside the LookML view, and wire all sets onto every measure via `drill_fields: [set_name*]`.

## Capabilities

### Modified Capabilities
- `workbook-inventory`: `DatasourceInventory` now carries `drill_paths: List[DrillPathInventory]`.
- `semantic-normalization`: `NormalizedDatasource` now carries `hierarchies: List[NormalizedHierarchy]`.
- `lookml-generation`: `render_view()` emits `set:` blocks and `drill_fields` on measures.

## Non-Goals

- Semantic graph representation of hierarchies (no `hierarchy` node type added — follow-on if needed).
- LLM-driven measure-to-hierarchy matching — all measures get all sets deterministically (Looker can refine post-migration).
- Validation of `set:` references in `validate_lookml_syntax` (current validator is brace/semicolon only).

## Impact

- `inventory/models.py` — new `DrillPathInventory` model; `DatasourceInventory` gets `drill_paths` field.
- `inventory/extractor.py` — `_extract_datasources()` parses `<drill-paths>` children.
- `semantic/models.py` — new `NormalizedHierarchy` model; `NormalizedDatasource` gets `hierarchies` field.
- `semantic/normalize.py` — `_normalize_datasources()` maps drill-paths to normalized hierarchies.
- `lookml/renderer.py` — `render_view()` emits `set:` blocks; measure rendering appends `drill_fields`.
- `tests/unit/test_inventory.py`, `test_normalization.py`, `test_lookml_generation.py` — new tests per TDD discipline.
- `tests/fixtures/` — new `workbook_with_drill_paths.twb` fixture.
