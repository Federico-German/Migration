## Context

The agent's analyze phase (`run_analyze_phase` in `agent/phases.py`) currently asks the LLM to classify all fields in a Tableau workbook from scratch via a ReAct loop + structured output call. On the Salesforce Open Pipeline workbook (328 fields), this produces 0 views because:

1. The ReAct loop's `update_semantic_model` tool writes a dict that fails `EnrichedSemanticModel` Pydantic validation (silently swallowed).
2. The structured output fallback asks the LLM to produce ~5,600 field values in one call (17 fields × 328 entries) — it times out or truncates (silently swallowed).
3. The final fallback returns `{"needs_human_review": True}` with zero views, killing downstream phases.

Meanwhile, three fully-tested deterministic pipelines exist but are completely disconnected from the agent: `normalize_inventory()`, `classify_field()`, `translate_formula()`, and even `render_view()`.

## Goals / Non-Goals

**Goals:**
- The analyze phase SHALL always produce a non-empty `EnrichedSemanticModel` for any parseable workbook, regardless of LLM availability or success.
- The deterministic classification, normalization, and formula translation pipelines SHALL be reused as the baseline — not reimplemented or duplicated.
- The LLM's role shifts to enrichment: descriptions, relationship inference, naming improvements, reclassification of ambiguous fields.
- Failed LLM enrichment SHALL fall back to the deterministic baseline, not to an empty model.
- Exceptions in the analyze phase SHALL be logged, not silently swallowed.

**Non-Goals:**
- Changing the `EnrichedSemanticModel` / `FieldSchema` Pydantic schemas. The baseline builder targets the existing schema.
- Modifying the generate or validate phases. Fixing the analyze phase's output is sufficient to unblock them.
- Adding deterministic fallbacks to the generate phase (that's a separate change — `render_view()` could serve a similar role there).
- Changing the ReAct loop engine (`_run_react_loop`). The loop itself works correctly.

## Decisions

### Decision 1: New `agent/baseline.py` module with `build_deterministic_baseline()`

A new module bridges the gap between inventory models and `EnrichedSemanticModel`. The function takes a single datasource dict (from `raw_inventory["datasources"][i]`) and returns an `EnrichedSemanticModel`-compatible dict.

**Rationale**: Keeps the mapping logic isolated and testable. The existing deterministic modules (`classification/rules.py`, `calculations/translator.py`, `semantic/normalize.py`) are consumed as-is — no changes to them.

**Alternatives considered**:
- *Inline in `phases.py`*: Rejected — the mapping logic is substantial and deserves its own module/tests.
- *Modify `normalize_inventory` to output `EnrichedSemanticModel` directly*: Rejected — that couples two schemas with different purposes. The baseline builder is the bridge.

### Decision 2: Category-to-LookML-type mapping table

A static mapping converts `ClassificationResult.category` to `FieldSchema.lookml_type`:

| `classify_field` category | `lookml_type` | `measure_type` |
|---|---|---|
| `dimension` | `dimension` | `None` |
| `measure` | `measure` | inferred from datatype |
| `date_dimension_group` | `dimension_group` | `None` |
| `calculated_dimension` | `dimension` | `None` |
| `calculated_measure` | `measure` | `"number"` |
| `unsupported` | `unsupported` | `None` |
| `needs_human_review` | `dimension` | `None` |

The measure_type inference follows the existing `_MEASURE_TYPE_MAP` in `lookml/renderer.py`: integer→sum, real→sum, string→count_distinct.

**Rationale**: Reuses the same mapping logic already proven in the renderer, but produces `FieldSchema` dicts instead of LookML text.

### Decision 3: Rehydrate inventory models from raw_inventory dict

`raw_inventory` is a `model_dump()` of `WorkbookInventory` that has been through `_redact_sensitive()`. To call `normalize_inventory()` and `classify_field()`, we need to reconstruct `WorkbookInventory` → `NormalizedDatasource` → `NormalizedField`. Pydantic's `model_validate()` handles this cleanly.

**Rationale**: The dict was produced from these models, so rehydration is safe. The alternative — rewriting classification to work on dicts — duplicates logic.

### Decision 4: Seed the ReAct loop store with baseline

Instead of `store: dict = {}`, the analyze phase seeds `store = {"model": baseline_dump}` before calling `_run_react_loop`. The LLM sees the baseline via `read_semantic_model` and can selectively update fields.

**Rationale**: The LLM starts from a complete model instead of nothing, making enrichment tractable. If the LLM never calls `update_semantic_model`, the baseline persists unchanged.

### Decision 5: Three-tier model resolution in run_analyze_phase

After the ReAct loop:
1. **Store model** (LLM-enriched baseline): validate with `EnrichedSemanticModel`. Use if valid.
2. **Deterministic baseline**: always valid by construction. Used if store model validation fails.
3. Never return an empty model.

The current structured-output fallback (cold `llm.with_structured_output()` call) is removed — it's redundant when the baseline exists and was the source of the 4-minute hang.

**Rationale**: The baseline guarantees a non-empty model. The structured-output call added latency without value once we have the baseline.

### Decision 6: Updated analyze prompt for enrichment role

The `ANALYZE_SYSTEM_PROMPT` is rewritten to instruct the LLM:
- "A deterministic baseline model has been pre-loaded via `read_semantic_model`."
- "Your job is to ENRICH it: add descriptions, infer relationships, improve naming for cryptic fields, reclassify `needs_human_review` fields."
- "Do NOT reclassify fields that already have confidence ≥ 0.85 unless you have strong reason."
- "Call `update_semantic_model` with the enriched model when done."

**Rationale**: Scoping the LLM to enrichment is a dramatically smaller task than full classification, reducing token usage and failure probability.

### Decision 7: Log exceptions instead of swallowing

Replace `except Exception: pass` with `except Exception as exc:` followed by logger.emit of the error. This applies to both the store model validation and any remaining error paths.

**Rationale**: Silent failure made the original bug invisible. Logging is the minimum fix.

## Risks / Trade-offs

- **Risk: Baseline model quality is lower than a successful LLM classification** → Mitigation: The baseline uses proven deterministic rules with confidence scores. Fields it can't classify get `needs_human_review` with confidence 0.0 — the LLM can upgrade these. The baseline is a floor, not a ceiling.

- **Risk: LLM overwrites good baseline classifications with worse ones** → Mitigation: The prompt instructs the LLM not to reclassify high-confidence fields. Additionally, we could add a post-enrichment validation that rejects per-field downgrades, but that's deferred to keep scope minimal.

- **Risk: Rehydrating WorkbookInventory from redacted dict may lose connection details** → Mitigation: `_redact_sensitive()` replaces server/dbname/password with `"[REDACTED]"`. The baseline builder doesn't need connection details — it uses field metadata (name, role, datatype, formula) which is preserved.

- **Trade-off: Removing the structured-output fallback** → We lose a potential recovery path, but the evidence shows it never succeeds on real workbooks (4-minute timeout, empty result). The baseline is strictly better.
