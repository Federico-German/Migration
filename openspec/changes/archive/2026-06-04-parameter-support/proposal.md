## Why

Tableau parameters referenced in calculated fields produce broken LookML. The formula translator flattens `[Parameter 1]` to a bare column name (`parameter_1`), the LLM then hallucinates a literal value (e.g., `1000`), and the semantic graph silently drops the cross-datasource dependency edge. This is a P0 regression: the previous run correctly generated `{% parameter %}` liquid syntax; this run does not. The existing specs for `workbook-inventory` and `semantic-model` already list parameters as expected objects but the implementation has never been built.

## What Changes

- **Extract Tableau parameters** from the `Parameters` datasource by detecting the `param-domain-type` XML attribute on `<column>` elements, capturing domain type, default value, allowed values, and range constraints.
- **Propagate parameter identity** through the normalized model so downstream stages know which fields are parameters vs. regular columns.
- **Translate parameter references** to LookML liquid syntax (`{% parameter name %}`) instead of bare column names in formula translation.
- **Render `parameter:` blocks** in LookML view files, with correct type mapping, default values, and allowed-value lists.
- **Resolve cross-datasource edges** in the semantic graph so parameter dependencies are not silently dropped.
- **Include parameter metadata** in the `EnrichedSemanticModel` so the LLM generate phase has full context.

## Capabilities

### New Capabilities
- `parameter-extraction`: Detect Tableau parameters via `param-domain-type`, extract their metadata, render LookML `parameter:` blocks, and emit `{% parameter %}` liquid references in calculated field SQL.

### Modified Capabilities
- `workbook-inventory`: Add parameter extraction scenarios (already mentioned in spec line 5 but no scenarios exist).
- `semantic-model`: Implement parameter node type and `parameter-used-by-calculated-field` edge (already specified in spec but not implemented).
- `calculation-translation`: Handle parameter references in formulas — emit liquid syntax instead of column names.
- `lookml-generation`: Render `parameter:` blocks and protect `{% %}` liquid tags from field-reference substitution.
- `deterministic-baseline`: Pass parameter context to translator and include parameter metadata in `FieldSchema`.

## Impact

- **Models**: `ParameterInventory` added to `inventory/models.py`; `is_parameter` + param metadata fields added to `NormalizedField` in `semantic/models.py`; `FieldSchema` in `agent/schemas.py` extended.
- **Extractor**: `inventory/extractor.py` — new branch in column loop for `param-domain-type` detection.
- **Normalizer**: `semantic/normalize.py` — parameter fields normalized with metadata preserved.
- **Translator**: `calculations/translator.py` — `translate_formula()` accepts parameter name set; `_translate_condition()`/`_translate_value()` emit liquid syntax for known parameters.
- **Renderer**: `lookml/renderer.py` — new `_render_parameter()` function; `_tableau_refs_to_lookml()` protects `{% %}` tags from regex mangling.
- **Graph**: `semantic/graph.py` — cross-datasource fallback lookup for parameter references; new edge type `calculated_field_depends_on_parameter`.
- **Baseline**: `agent/baseline.py` — passes parameter context through to translator.
- **Test fixture**: New `.twb` file with a `Parameters` datasource containing range, list, and all-domain parameters.
- **No new dependencies.**
