## Context

The migration pipeline (ingest → analyze → decide → generate → validate) already flags low-confidence and unsupported fields via `DecisionEngine`. The UI monitor page shows `DecisionCard` widgets for in-flight assisted-mode decisions (accept/override a LookML type). After the pipeline completes, the explore page lets users browse results and change field types via `FieldEditor`.

What's missing is a way for consultants to **see and edit the actual generated LookML** for flagged fields after the pipeline finishes. The current `FieldEditor` only lets you change the `lookml_type` dropdown — there's no code editor and no way to save edited LookML back to the generated files.

This is the minimal first step: a review page with a LookML editor, field overrides persistence, and a "apply overrides" action. AI advisor and reviewer roles will be layered on top in a future iteration.

## Goals / Non-Goals

**Goals:**
- Let consultants view and hand-edit generated LookML for flagged fields
- Persist edits as field overrides without destroying the original output
- Patch generated `.lkml` files with accepted overrides
- Show a review entry point on the monitor page when flagged fields exist

**Non-Goals:**
- AI advisor or reviewer LLM calls (future enhancement)
- Modifying the LangGraph pipeline or `DecisionEngine`
- Regenerate flow (re-running generate+validate with overrides)
- Full LookML language server / autocomplete

## Decisions

### Decision 1: Review workflow is API-driven, post-pipeline

**Choice:** Separate REST endpoints invoked after pipeline completion. No LangGraph involvement.

**Rationale:** The pipeline completes normally and writes artifacts to disk. The review page reads those artifacts, presents an editor, and saves overrides via simple REST calls. No checkpointing or graph interrupts needed.

### Decision 2: Field override persistence via JSON file

**Choice:** `{run_dir}/field_overrides.json` — a flat JSON array of override entries.

```
[
  {
    "field": "order_facts.profit_ratio",
    "view": "order_facts",
    "lookml": "measure: profit_ratio { ... }",
    "accepted_at": "2026-06-10T19:00:00Z"
  }
]
```

**Alternatives considered:**
- **(A) Patch `normalized_semantic_model.json` directly**: Destructive — loses the original auto-generated state.
- **(B) Separate JSON file (chosen)**: Non-destructive, simple, inspectable. `apply_overrides()` reads it and patches `.lkml` files.

### Decision 3: Apply-overrides uses regex-based field block replacement

**Choice:** Find the field block by matching `(dimension|measure|dimension_group|filter|parameter): <field_name> {` and replace everything through the matching closing `}`.

**Alternatives considered:**
- **(A) Re-render from model**: Would require re-running the entire LookML renderer.
- **(B) Regex block replacement (chosen)**: Generated `.lkml` files have predictable structure. Targeted replacement is simpler.
- **(C) `lkml` Python package**: More robust but adds a dependency. Can upgrade later if needed.

### Decision 4: CodeMirror 6 for the LookML editor

**Choice:** CodeMirror 6 with basic LookML keyword highlighting.

**Alternatives considered:**
- **(A) Monaco Editor**: ~2 MB bundle, overkill for field-level editing.
- **(B) CodeMirror 6 (chosen)**: ~100 KB, modular. Basic keyword highlighting + brace matching.
- **(C) Plain `<textarea>`**: No syntax highlighting. Too minimal.

### Decision 5: Data flow

```
┌──────────────┐         ┌──────────────┐         ┌──────────────┐
│  Pipeline    │         │  Review API  │         │  Review UI   │
│  (completed) │         │  (FastAPI)   │         │  (Next.js)   │
└──────┬───────┘         └──────┬───────┘         └──────┬───────┘
       │                        │                        │
       │  writes artifacts      │                        │
       │  to run_dir/           │                        │
       ▼                        │                        │
  ┌─────────┐                   │                        │
  │run_dir/ │◄──── reads ───────┤                        │
  │ model   │                   │                        │
  │ lookml/ │                   │  GET /review-summary   │
  └─────────┘                   │◄───────────────────────┤
                                │  { needs_review: 6 }   │
                                │───────────────────────▶│
                                │                        │
                                │  GET /fields/{f}/ctx   │
                                │◄───────────────────────┤
                                │  { formula, lookml }   │
                                │───────────────────────▶│
                                │                        │
                                │                        │  user edits
                                │                        │  LookML in editor
                                │                        │
                                │  PUT /fields/{f}/acpt  │
                                │◄───────────────────────┤
                                │    writes to           │
                                │    field_overrides.json │
                                │                        │
                                │  POST /apply-overrides  │
                                │◄───────────────────────┤
                                │    patches .lkml files │
                                │                        │
                                │  { patched_files }     │
                                │───────────────────────▶│
                                │                        │  → /explore/{id}
```

## Risks / Trade-offs

- **[Regex-based .lkml patching is fragile]** → If the LookML generator changes output format, the regex may break. Mitigation: comprehensive unit tests for `apply_overrides()`; if regex fails, fall back to appending overrides as a comment block.
- **[No LLM assistance in v1]** → Consultants must know LookML to edit. Mitigation: this is the target audience (consultants already know LookML); AI advisor/reviewer will be added in a future iteration.
- **[CodeMirror LookML grammar]** → Custom language mode for keyword highlighting. LookML syntax is stable so maintenance is minimal.

## Open Questions

1. **Should the field context endpoint extract the specific LookML block for the field, or return the entire view file?** Extracting the block is cleaner for the editor, but the user might want surrounding context.
2. **Should we show all fields on the review page (with review-needed fields highlighted), or only fields that need review?** Starting with review-only is simpler.
