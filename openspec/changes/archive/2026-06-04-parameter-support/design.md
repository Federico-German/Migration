## Context

Tableau parameters are user-defined variables that live in a synthetic `Parameters` datasource. They are distinguished from regular fields by the `param-domain-type` XML attribute on `<column>` elements. Parameters can be of type `range` (numeric/date slider), `list` (discrete allowed values), or `all` (any value).

Currently, the pipeline has no concept of parameters. The extractor treats them as regular calculated fields, the translator flattens `[Parameter 1]` to `parameter_1` (a bare column name), the graph builder looks up references only within the same datasource (so cross-datasource parameter refs are silently dropped), and the LLM receives no parameter context — causing it to hallucinate literal values.

In LookML, parameters are declared with `parameter:` blocks inside views and referenced via `{% parameter name %}` liquid syntax — fundamentally different from `${field_name}` dimension/measure references.

### Constraints
- TDD is mandatory: RED → GREEN → REFACTOR for every behavior.
- Frozen Pydantic models — all model changes must maintain `frozen=True`.
- Deterministic pipeline — parameter extraction and rendering must be LLM-free and byte-identical across runs.
- No new external dependencies.

## Goals / Non-Goals

**Goals:**
- Detect Tableau parameters via `param-domain-type` during extraction.
- Propagate parameter identity (metadata, domain, defaults) through the normalized model.
- Emit `{% parameter name %}` liquid syntax in translated SQL for formulas that reference parameters.
- Render `parameter:` blocks in LookML view output.
- Resolve cross-datasource parameter dependency edges in the semantic graph.
- Include parameter metadata in the `EnrichedSemanticModel` so the LLM has full context.

**Non-Goals:**
- `{% condition %}` / `{% endcondition %}` templated filter syntax (used for filter-on-parameter patterns; rare and can be a follow-up).
- Embedding-based parameter detection (e.g., detecting parameters referenced by name in LLM-generated SQL); detection is XML-based only.
- Parameter-to-parameter references (one parameter's default referencing another parameter).
- Creating a shared `parameters.view.lkml` with `extends:` — parameters placed in the first referencing view for now.
- UI for parameter value selection in the migration tool.

## Decisions

### Decision 1: Parameter placement strategy — First-reference view

Parameters are placed in the **first view that references them** (by datasource processing order). If no view references a parameter, it is rendered in a standalone `parameters` view only if it was the only datasource.

**Alternatives considered:**
- *All-referencing* (duplicate `parameter:` block in every view): LookML-invalid — parameter names must be unique per model.
- *Shared `parameters.view.lkml` with `extends:`*: Cleanest Looker pattern but adds structural complexity (includes, extends). Deferred as enhancement.
- *Always standalone view*: Loses co-location with the fields that reference the parameter.

### Decision 2: New `ParameterInventory` model vs. reuse `CalculatedFieldInventory`

Introduce a new `ParameterInventory` Pydantic model in `inventory/models.py` and a `parameters: List[ParameterInventory]` field on `DatasourceInventory`. Parameters are structurally different from calculated fields (they have domain type, range, allowed values, a default value formula that's a literal, not a field reference).

**Alternatives considered:**
- *Add `is_parameter` flag to `CalculatedFieldInventory`*: Muddies the model — parameters don't have `referenced_fields` or meaningful `formula` in the same sense.
- *Flat dict*: Loses type safety and Pydantic validation.

### Decision 3: NormalizedField gets parameter metadata fields

Add optional fields to `NormalizedField`: `is_parameter`, `param_domain_type`, `param_default_value`, `param_allowed_values`, `param_range`. This keeps the single-list `fields` structure on `NormalizedDatasource` so that downstream stages (renderer, graph builder) iterate one list.

**Alternatives considered:**
- *Separate `NormalizedParameter` model + separate list*: Doubles iteration paths in renderer and graph builder. More type-safe but higher coupling cost.
- *Encode in `formula` field*: Fragile, loses structured metadata.

### Decision 4: Translator receives parameter context as a dict

`translate_formula()` gains an optional `parameters: dict[str, str] = {}` argument mapping raw bracket names (e.g., `"[Parameter 1]"`) to normalized LookML names (e.g., `"sales_threshold"`). When `_translate_condition()` or `_translate_value()` encounters a known parameter reference, it emits `{% parameter normalized_name %}` instead of calling `_field_name_to_sql()`.

**Alternatives considered:**
- *Post-process SQL to replace column refs with liquid*: Fragile — can't distinguish `parameter_1` (from a parameter) from `parameter_1` (a regular field named that).
- *Global parameter registry*: Violates the closure/dependency-injection pattern established for the agent.

### Decision 5: Liquid tag protection in `_tableau_refs_to_lookml()`

The regex that converts bare identifiers to `${field}` must skip content inside `{% ... %}` liquid tags. Implementation: protect liquid tags with placeholders before regex substitution, restore after.

### Decision 6: Graph builder cross-datasource fallback

The dependency edge loop gains a fallback: if `field_id_by_raw.get((ds.id, ref))` returns None, try `field_id_by_raw_global.get(ref)`. Use edge type `calculated_field_depends_on_parameter` for cross-datasource parameter edges to distinguish them from same-datasource field edges.

## Risks / Trade-offs

- **Parameter name collisions**: Two parameters with captions that normalize to the same snake_case identifier → Mitigation: `resolve_collisions()` already handles this for fields; parameters join the same collision pool.
- **Parameter referenced from multiple views**: Only placed in one view; other views reference it via `{% parameter view_name.param_name %}` → Mitigation: For v1, this is a known limitation documented in warnings. Cross-view parameter references are rare in practice.
- **Frozen model breakage**: Adding fields to `NormalizedField` and `DatasourceInventory` could break existing serialized data → Mitigation: All new fields have defaults (`False`, `None`, `[]`), so existing serialized JSON round-trips safely.
- **Regex liquid protection edge cases**: Nested or malformed `{% %}` tags → Mitigation: Tableau formulas don't produce nested liquid; only our translator emits them, so they're always well-formed.
