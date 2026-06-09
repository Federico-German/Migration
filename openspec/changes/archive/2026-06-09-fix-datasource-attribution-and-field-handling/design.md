## Context

QA testing of the HR Attrition Analysis workbook revealed 6 bugs (HR-001 through HR-006) that trace to defects in the extraction → normalization → baseline → rendering pipeline. Three bugs (HR-001, HR-002, HR-004) share a single upstream root cause: the worksheet extractor loses per-datasource field provenance, causing field leakage across datasource boundaries. The remaining three are independent: bin metadata is discarded (HR-003), parameter `lookml_type` is wrong (HR-005), and measure-type inference defaults to `sum` too aggressively (HR-006).

### Current Data Flow (broken path)

```
_extract_worksheets()                    _backfill_fields_from_worksheets()
┌─────────────────────────┐              ┌──────────────────────────────────┐
│ <datasource-dependencies│              │ ws.datasource_name = first dep  │
│   datasource="A">       │              │ ws.used_fields = ALL fields     │
│   <column name="X"/>    │─────────────▶│                                 │
│ <datasource-dependencies│  flat list   │ Backfill adds X,Y to ds "A"    │
│   datasource="B">       │              │ even though Y belongs to "B"   │
│   <column name="Y"/>    │              │ ← BUG: cross-contamination     │
└─────────────────────────┘              └──────────────────────────────────┘
```

### Fixed Data Flow (target)

```
_extract_worksheets()                    _backfill_fields_from_worksheets()
┌─────────────────────────┐              ┌──────────────────────────────────┐
│ <datasource-dependencies│              │ per_ds_fields["A"] = [X]        │
│   datasource="A">       │              │ per_ds_fields["B"] = [Y]        │
│   <column name="X"/>    │─────────────▶│                                 │
│ <datasource-dependencies│  per-DS map  │ Backfill adds X to ds "A" only │
│   datasource="B">       │              │ Backfill adds Y to ds "B" only │
│   <column name="Y"/>    │              │ ← CORRECT: no cross-contamination│
└─────────────────────────┘              └──────────────────────────────────┘
```

## Goals / Non-Goals

**Goals:**
- Fix multi-datasource field attribution so each view contains only its own datasource's fields
- Support Tableau `class="bin"` calculations with static and dynamic bin rendering in LookML
- Correct parameter metadata in field_mapping.csv (`lookml_type: "parameter"`)
- Improve measure-type inference using worksheet `derivation` signals

**Non-Goals:**
- LLM-driven measure-type inference (fields with zero XML evidence remain `sum`)
- Refactoring the ReAct loop or generate phase architecture
- Frontend or API changes
- Handling non-bin calculation classes (e.g., `class="tableau"` is already handled)

## Decisions

### Decision 1: Per-datasource field tracking in WorksheetInventory

**Choice:** Add `fields_by_datasource: Dict[str, List[FieldRef]]` to `WorksheetInventory`; keep `used_fields` as a computed property for backward compatibility.

**Why over alternatives:**
- *Alternative A — Drop `used_fields` entirely:* Would break all existing tests and consumers. Rejected.
- *Alternative B — Only fix the backfill to filter by name patterns:* Fragile; name patterns don't reliably identify datasource ownership. Rejected.
- *Alternative C (chosen) — Add structured field, keep `used_fields` as union:* Backward-compatible, clean data model, fix is in the right place (extraction, not downstream).

**Impact:** `WorksheetInventory` gains one new field. `_extract_worksheets` builds the per-DS map. `_backfill_fields_from_worksheets` iterates the map instead of the flat list. `used_fields` becomes the union of all values (backward compat). The model stays frozen — `fields_by_datasource` is constructed at extraction time.

### Decision 2: Bin metadata on CalculatedFieldInventory + NormalizedField

**Choice:** Add optional fields to both models: `calculation_class: Optional[str]`, `bin_size: Optional[float]`, `bin_size_parameter: Optional[str]`, `bin_peg: Optional[float]`.

**Why:** These are attributes of the XML `<calculation>` element that are currently discarded. They must survive extraction → normalization → baseline → rendering. Adding them to the existing models (rather than a separate model) follows the established pattern for `aggregation`, `formula`, `referenced_fields`.

**Alternative considered:** A separate `BinMetadata` model composed into `CalculatedFieldInventory`. Rejected as over-engineering for 4 optional scalar fields.

### Decision 3: Tier boundary computation for static bins

**Choice:** Compute tier boundaries deterministically: `tiers = [peg + i * size for i in range(N)]` where `N` is capped at 20 to avoid Looker rendering issues. The cap of 20 is reasonable for most real-world bin use cases.

**Why:** Looker `type: tier` requires explicit boundary values. The XML provides `size` and `peg` but not the boundaries themselves. Since we don't know the data range, we generate a reasonable set of boundaries. 20 tiers covers most practical distributions.

**Alternative considered:** Querying the data source for min/max values to compute exact boundaries. Rejected — the pipeline operates offline from the data, and this would require a live connection.

### Decision 4: Parameter `lookml_type` fix

**Choice:** Single-line change in `_build_parameter_field_dict`: `"lookml_type": "dimension"` → `"lookml_type": "parameter"`.

**Why:** The renderer already uses `is_parameter` to decide rendering (parameter block vs dimension block), so this change only affects metadata consumers (field_mapping.csv, `build_result()`). The `FieldSchema` Pydantic model's `lookml_type` field is a string — no enum constraint to update.

**Also needed:** `cli.py` `build_result()` status logic: `"parameter"` should map to `status="mapped"` (currently only `"unsupported"` is non-mapped).

### Decision 5: Worksheet derivation as measure-type Tier 1.5

**Choice:** Extract `derivation` attribute from worksheet `<column>` elements during `_extract_worksheets`. Propagate as an optional `derivation: Optional[str]` on `FieldRef`. In `_infer_measure_type`, add a new tier between aggregation (Tier 1) and name heuristics (Tier 2) that maps `derivation` values: `"Avg"` → `"average"`, `"Sum"` → `"sum"`, `"Count"` → `"count"`, etc.

**Why:** The `derivation` attribute is explicit XML evidence of how Tableau uses a field in practice. It's more reliable than name heuristics but less authoritative than the `aggregation` attribute (which is the column's declared default).

**Limitation:** Only fields actually used in worksheets will have `derivation` signals. Unused fields fall through to existing heuristics.

### Decision 6: Propagating derivation from worksheets to datasource fields

**Choice:** During `_backfill_fields_from_worksheets`, when a field already exists in the datasource but the worksheet provides a `derivation` attribute, update the field's `aggregation` only if it's currently `None`. This piggybacks on the existing backfill pass without a separate traversal.

**Why over alternatives:**
- *Alternative A — Separate pass after backfill:* Would require another iteration over all worksheets/datasources. Rejected as unnecessary.
- *Alternative B — Store derivation separately and merge later:* More complex, same end result. Rejected.
- *Alternative C (chosen) — Enrich during backfill:* Minimal code change, single pass, respects existing aggregation priority.

## Risks / Trade-offs

- **`WorksheetInventory` model change breaks frozen constraint** → Use `model_copy(update=...)` pattern already established in `_backfill_fields_from_worksheets`. The `fields_by_datasource` dict is constructed at creation time in `_extract_worksheets`, not mutated later.
- **Tier boundary cap at 20 may miss outlier ranges** → Mitigation: add a `description:` to the LookML noting the tier count assumption. Users can adjust tiers in Looker.
- **Derivation signal only covers fields used in worksheets** → Mitigation: unused fields retain existing behavior (name heuristics → datatype fallback). This is acceptable since unused fields are less critical for migration correctness.
- **Existing test fixtures may not exercise multi-datasource backfill** → Mitigation: HR Attrition workbook becomes a new test fixture. Existing fixtures (superstore, salesforce, edge cases) get regression tests verifying no behavioral change.
