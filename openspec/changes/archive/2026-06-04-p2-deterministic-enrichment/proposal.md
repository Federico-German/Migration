## Why

The deterministic baseline path produces low-quality output for four common scenarios: calculated field names like `calculation_1151795661855404035` persist into LookML; every measure defaults to `type: sum` regardless of Tableau's aggregation metadata or field name signals; no field is ever marked `primary_key: yes`; and only 4 formula patterns translate deterministically while common functions (IIF, CASE/WHEN, DATEADD, DATEDIFF) fall through to `needs_human_review`. These gaps force unnecessary LLM round-trips in auto mode and produce unusable output in deterministic-only mode.

## What Changes

- **Prefer caption over internal name for calculated fields** — when Tableau provides a `caption` attribute (e.g. `"Profit Ratio"`), use it instead of the internal `[Calculation_1151795661855404035]` identifier for normalization and labeling.
- **Extract `aggregation` attribute from Tableau XML** — add `aggregation` field to `FieldRef` and `CalculatedFieldInventory`, populate it from `<column aggregation="...">` during extraction.
- **Smarter measure-type inference** — use the extracted `aggregation` attribute first, then field-name heuristics (`*_count` → count, `avg_*` → average, `total_*` → sum), then fall back to current datatype-based logic.
- **Primary key heuristic** — detect the best PK candidate per view using name patterns (`id`, `*_id`, `*_key`, `pk`) constrained to dimension role and integer/string datatype. Select at most one per view.
- **Expand deterministic formula patterns** — add IIF, CASE/WHEN with multiple branches, DATEADD, DATEDIFF, CONTAINS, LEFT/RIGHT, and ROUND to the regex-based translator.

## Capabilities

### New Capabilities
- `primary-key-detection`: Heuristic detection of primary key fields per view, selecting the best candidate from name/role/datatype signals.
- `expanded-formula-translation`: Deterministic translation of IIF, CASE/WHEN, DATEADD, DATEDIFF, CONTAINS, LEFT/RIGHT, and ROUND Tableau formulas to SQL candidates.

### Modified Capabilities
- `calculation-translation`: Adding new supported patterns (IIF, CASE/WHEN, date functions, string functions, ROUND) to the deterministic translator.
- `deterministic-baseline`: Measure-type inference uses aggregation metadata + name heuristics. Calculated fields use caption for naming. Primary key candidate is detected per view.
- `workbook-inventory`: `FieldRef` and `CalculatedFieldInventory` gain an `aggregation` optional field extracted from Tableau XML.

## Impact

- **Models**: `FieldRef`, `CalculatedFieldInventory` gain `aggregation: Optional[str]` field.
- **Extractor**: `inventory/extractor.py` reads `aggregation` attribute from `<column>` elements.
- **Normalizer**: `semantic/normalize.py` prefers `caption` over `name` for calculated fields.
- **Baseline**: `agent/baseline.py` — smarter `_infer_measure_type`, new `_detect_primary_key` heuristic.
- **Translator**: `calculations/translator.py` — ~8 new regex patterns + helper functions.
- **Renderer**: `lookml/renderer.py` — `_MEASURE_TYPE_MAP` updated, `primary_key: yes` emitted.
- **Tests**: New unit tests for every new pattern; existing tests remain unchanged.
- **No new dependencies.**
