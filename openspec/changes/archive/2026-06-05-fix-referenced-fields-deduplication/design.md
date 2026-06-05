## Context

`_extract_field_references` in `inventory/extractor.py` uses `re.findall` against the pattern `\[([^\[\]]+)\]` to collect all bracket-enclosed names from a Tableau formula string. `findall` returns one match per occurrence in the string, not per unique value. The result is passed directly into a list comprehension with no deduplication step:

```python
_FIELD_REF_RE = re.compile(r"\[([^\[\]]+)\]")

def _extract_field_references(formula: str) -> List[str]:
    return [f"[{m}]" for m in _FIELD_REF_RE.findall(formula)]
```

For the formula `IF [Profit] > 0 THEN 1 ELSEIF [Profit] = 0 THEN 0 END`, `findall` yields `["Profit", "Profit"]`, and the function returns `["[Profit]", "[Profit]"]`.

This value is stored directly in `CalculatedFieldInventory.referenced_fields` (frozen Pydantic model), passed through `normalize.py` without transformation, and iterated in `graph.py` to build dependency edges.

## Goals / Non-Goals

**Goals:**
- `_extract_field_references` returns each field reference at most once.
- First-occurrence order is preserved (consistent, deterministic output).
- No interface changes — callers and models are unaffected.

**Non-Goals:**
- Changing the `List[str]` type to `Set[str]` on the model — unnecessary and would break callers that iterate in order.
- Deduplicating edges in `graph.py` — the root cause is upstream; fixing there is sufficient.

## Decisions

### Decision 1: Use `list(dict.fromkeys(...))` for deduplication

`dict.fromkeys(iterable)` discards duplicates while preserving insertion (first-occurrence) order, which has been guaranteed in Python 3.7+. It is the idiomatic one-liner for this pattern.

**Alternatives considered:**
- `list(set(...))` — loses order; non-deterministic output in tests.
- Explicit `seen`-set loop — more verbose, no advantage over `dict.fromkeys`.
- Deduplicating in `graph.py` — treats the symptom, not the cause; the inventory model would still carry incorrect data.

### Decision 2: Fix at the source (`_extract_field_references`), not downstream

`CalculatedFieldInventory` is frozen; deduplication must happen before construction. `_extract_field_references` is the single construction point, making it the correct place to enforce the invariant.

## Risks / Trade-offs

- **Minimal**: This is a one-line change to a private helper with a single call site. No interface changes, no model changes, no downstream behavioral changes beyond correcting the data.
- **Existing test coverage**: `test_calculated_fields_have_dependencies` only asserts `len > 0`, so it will not catch regressions. New targeted tests are required (see tasks).
