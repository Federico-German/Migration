## Why

QA testing of the HR Attrition Analysis workbook exposed 6 bugs (HR-001 through HR-006) that reveal systemic defects in multi-datasource field attribution, bin-type calculation handling, parameter metadata reporting, and measure-type inference. Three of the six bugs share a single upstream root cause: the worksheet extractor loses per-datasource field provenance, causing fields to leak across datasource boundaries and producing structurally invalid LookML output. These bugs affect any workbook with more than one datasource — not just this fixture — making them high-priority for migration correctness.

## What Changes

- **Fix worksheet field provenance**: Track which datasource each worksheet field belongs to so that `_backfill_fields_from_worksheets` only adds fields to their owning datasource. This single fix resolves HR-001 (wrong datasource fields), HR-002 (duplicate CSV rows), and HR-004 (calculation stubs duplicated).
- **Extract bin calculation metadata**: Capture `class`, `size`, `size-parameter`, and `peg` attributes from `<calculation>` XML elements. Carry this metadata through normalization and emit `type: tier` (static bins) or dynamic SQL (parameter-driven bins) in LookML output. Resolves HR-003.
- **Fix parameter `lookml_type` in baseline**: Change `_build_parameter_field_dict` to emit `lookml_type: "parameter"` instead of `"dimension"`, and plumb the `"parameter"` type through the field mapping CSV generation. Resolves HR-005 and the systemic BUG-016 from the Superstore report.
- **Improve measure-type inference**: Add a worksheet-derived aggregation signal (extract `derivation` attribute from worksheet column contexts) as a new tier in the `_infer_measure_type` cascade, reducing false `type: sum` defaults for fields like ratings, scores, and durations. Partially resolves HR-006.

## Non-goals

- Full semantic measure-type inference via LLM (HR-006 notes some fields have no XML evidence at all — those remain `sum` with `needs_human_review`).
- Refactoring the LLM ReAct loop or the generate phase's per-view architecture.
- Changes to the frontend UI or API layer.

## Capabilities

### New Capabilities
- `bin-calculation-translation`: Extraction, normalization, and LookML rendering of Tableau `class="bin"` calculations — both static-size bins (`type: tier`) and parameter-driven dynamic bins.

### Modified Capabilities
- `workbook-inventory`: Worksheet extraction must track per-datasource-dependency field provenance; backfill must respect datasource ownership boundaries.
- `deterministic-baseline`: Parameter fields must emit `lookml_type: "parameter"` (not `"dimension"`); measure-type inference gains a worksheet-derivation tier.
- `lookml-generation`: Renderer must handle bin/tier fields and correctly type `"parameter"` lookml_type without emitting `sql_table_name` or field blocks.
- `migration-reporting`: `field_mapping.csv` must classify parameters as `"parameter"`, not `"dimension"`, and must not contain duplicate rows from cross-datasource contamination.

## Impact

- **Models changed**: `CalculatedFieldInventory` (add bin attrs), `WorksheetInventory` (per-DS field tracking), `NormalizedField` (carry bin metadata)
- **Core modules**: `inventory/extractor.py`, `inventory/models.py`, `semantic/normalize.py`, `semantic/models.py`, `agent/baseline.py`, `lookml/renderer.py`, `cli.py`
- **Test surface**: All existing fixture workbooks (superstore, salesforce, edge cases) need regression coverage; new HR Attrition fixture required
- **No API/UI changes**: All fixes are in the backend pipeline
- **No new dependencies**
