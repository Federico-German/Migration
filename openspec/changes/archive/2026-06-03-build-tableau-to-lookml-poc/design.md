## Context

The POC migrates Tableau workbook content to LookML through a deterministic intermediate representation, with OpenAI used only for narrowly scoped reasoning tasks. The system is greenfield (no existing modules to integrate with), single-user, runs locally, and writes filesystem artifacts. Inputs are `.twb` (XML) and `.twbx` (zip-packaged) workbooks. The first target output format is LookML; future targets (dbt Semantic Layer, Cube, MetricFlow, custom YAML) must be addable without restructuring the upstream pipeline.

The dominant constraint is auditability. Every migration decision must be traceable to a source object, recorded with confidence and reason, and reversible by human review. The dominant risk is that LLM output silently produces incorrect LookML — so the architecture treats OpenAI output as suggestions, never as authoritative, and never on the critical path for parsing, normalization, graph construction, file writing, or validation.

TDD is non-negotiable: every behavior in `specs/` is preceded by a failing test before any implementation. `tasks.md` sequences work as RED → GREEN → REFACTOR per behavior.

## Goals / Non-Goals

**Goals:**

- Deterministic, reproducible pipeline from Tableau workbook → semantic graph → LookML, with byte-identical output for the same input (excluding timestamps in reports).
- Auditable migration: every generated artifact traces back to a decision record, every LLM-assisted decision records provider/model/input summary/output summary/confidence/reason/human-review flag, every unsupported feature is documented and excluded from valid LookML.
- Safe handling of risky Tableau constructs (LOD expressions, table calculations, fanout-prone joins, visualization-context calculations) — detected, classified, never silently emitted as LookML.
- Auto mode (no pauses, documents all assumptions) and assisted mode (structured decision requests with clear options, pause/resume).
- OpenAI behind a provider abstraction with `temperature: 0`, environment-variable API key, sensitive-metadata redaction, malformed-output fallback to `needs_human_review`, and timeout/retry handling.
- A LangGraph-compatible workflow with explicit nodes, failure short-circuit, and resumable state.
- TDD enforcement: every spec scenario corresponds to a test that fails before implementation.

**Non-Goals:**

- Full Tableau-to-Looker parity. The POC supports a deliberately small subset of Tableau calculation syntax and a small subset of LookML features.
- Recreating Tableau dashboard visual layouts in Looker.
- Tableau Server / Cloud integration, Looker API deployment, live result comparison.
- Full coverage of table calculations or LOD expressions (these are detected and flagged, not translated).
- Production-grade UI, multi-tenant SaaS, enterprise auth, permission migration.
- Migrating Tableau extracts into database models.
- Automatic remediation of fanout risks (only detection + warning).

## Decisions

### Decision 1: Deterministic-first pipeline; OpenAI only at narrow seams

Pipeline stages are pure functions over typed data (Pydantic models). OpenAI is invoked only from `classification`, `calculations` (for ambiguous translation candidates), `decisions` (assisted-mode option generation), and `reporting` (narrative summaries) — and only when LLM features are enabled in config. All four entry points go through `llm/provider.py`, which records an `LLMAuditRecord` for every call.

**Alternatives considered:**
- *One-shot LLM conversion (Tableau XML → LookML)*: rejected. Silent semantic errors are the dominant failure mode and there is no audit trail.
- *LLM-in-the-loop at every stage*: rejected. Non-deterministic parsing and normalization would make snapshot tests impossible and audit reports unreliable.

**Why this matters:** Determinism preserves snapshot testability. Audit records exist for every LLM-influenced decision. Parsing and validation remain reproducible without API access (CI does not require `OPENAI_API_KEY`).

### Decision 2: Pydantic for typed schemas; NetworkX for graph backbone

All inter-stage data uses Pydantic models (e.g., `WorkbookInventory`, `NormalizedWorkbook`, `SemanticGraph`, `MigrationDecision`, `LLMAuditRecord`). The semantic graph is backed by `networkx.DiGraph` but exposed through a thin wrapper that returns Pydantic `SemanticNode` / `SemanticEdge` objects on serialization.

**Alternatives considered:**
- *Plain dicts*: rejected. Type errors would surface late and snapshot diffs would be noisier.
- *Custom graph class*: deferred. NetworkX is well-tested and the wrapper keeps the abstraction thin enough to swap later.

### Decision 3: Stable ID strategy

IDs are derived deterministically from `(object_type, normalized_name, parent_scope_id)` via SHA-256 prefix truncation (16 hex chars) and a human-readable prefix (`workbook_`, `dashboard_`, `field_`, etc.). Collisions resolve by appending a deterministic suffix derived from the original Tableau-internal ID when present, otherwise by ordinal index within the parent scope.

**Why:** Same input must produce the same IDs across runs (snapshot tests, decision-log replay, validation re-runs). Tableau-internal IDs are preserved alongside the generated stable IDs in the normalized model.

### Decision 4: Name normalization

`snake_case` by default, ASCII-only, identifiers stripped to `[a-z0-9_]`. Original Tableau display names are preserved in a `label` field on every normalized object. Collisions resolve by appending `_2`, `_3`, ... in deterministic order over the source list.

### Decision 5: Workflow orchestration via LangGraph

A `langgraph.graph.StateGraph` with one node per pipeline stage, sharing a single Pydantic `WorkflowState`. Auto mode runs the graph to completion. Assisted mode short-circuits when a `DecisionRequest` is emitted; state is serialized to disk so a human can respond and resume.

**Alternatives considered:**
- *Plain function composition*: rejected. Pause/resume and state inspection require a workflow framework, and LangGraph is the stated choice.

### Decision 6: OpenAI provider abstraction

`llm/provider.py` defines `LLMProvider` (Protocol) and `OpenAIProvider` (the only implementation for this POC). Config validates `llm.provider == "openai"` and rejects others. `OPENAI_API_KEY` is read at provider initialization; absence raises `MissingCredentialsError` only when an LLM call is actually attempted (deterministic-only runs do not require it). Default `temperature: 0`, `max_retries: 3`, `timeout_seconds: 60`. Retries use exponential backoff; on exhaustion the call returns a fallback result and the workflow records a warning.

### Decision 7: Sensitive-metadata redaction before any LLM call

Connection strings, database passwords, API keys, server hostnames, and user identifiers are stripped from any context object before serialization to the LLM. A `Redactor` utility runs as the last step inside `OpenAIProvider.call()` against a whitelist of allowed fields per call type. Tests assert that known sensitive fields never appear in recorded prompts.

### Decision 8: Validation as a gate, not advisory

`run_validation` is a workflow node that runs after artifact writing. Failures are reported in the validation report but do not delete or rewrite artifacts. Specific failures are non-negotiable:
- Unsupported calculation emitted as valid LookML → fail.
- Duplicate normalized identifiers in scope → fail.
- Risky item without a decision record → fail.
- LLM-assisted output influencing migration without an audit record → fail.
- Sensitive metadata present in any output file or recorded prompt → fail.

### Decision 9: Artifact layout

```
output/
  lookml/
    models/migrated.model.lkml
    views/*.view.lkml
  reports/
    migration_report.md
    decision_log.md
    field_mapping.csv
    unsupported_features.md
    validation_report.md
    warnings.md
  semantic_graph.json
  inventory.json
  normalized_semantic_model.json
  llm/llm_audit_log.json   # optional; only present when LLM was used
```

### Decision 10: CLI surface

`typer` for the CLI:
- `tableau-migrate analyze <file> --output <dir>` — produces inventory + semantic graph + report only.
- `tableau-migrate migrate <file> --target lookml --mode {auto|assisted} --output <dir> [--config <path>]`
- `tableau-migrate validate <dir>` — runs validation against a previously generated output directory.

Assisted mode pauses by writing a `decision_request.json` file in `<output>/decisions/pending/` and exiting non-zero with a specific exit code. The user fills in `decision_response.json` and re-runs the same command; the workflow resumes from saved state.

### Decision 11: Testing strategy

- **Unit tests**: per module, fixture-driven, no network. Snapshot tests (via `pytest-regressions`) for generated LookML, semantic graph JSON, and report markdown.
- **Integration tests**: end-to-end on `tests/fixtures/simple_workbook.twb`, `simple_packaged_workbook.twbx`, `workbook_with_calculations.twb`, `workbook_with_unsupported_features.twb`. Assert determinism by running twice and diffing outputs.
- **LLM tests**: `OpenAIProvider` is mocked at the SDK boundary. A dedicated test verifies that deterministic paths (parsing, normalization, graph build, validation) never construct an `OpenAIProvider` instance and never call its `call()` method.
- **Redaction tests**: explicit assertions that known-sensitive fields never appear in any recorded prompt.

## Risks / Trade-offs

- **Risk: Tableau XML schema variation across versions** → Mitigation: handcrafted minimal fixtures cover the core elements the POC depends on; unknown elements are logged as warnings rather than crashing parsing. Document the Tableau versions the POC was tested against.
- **Risk: Semantically wrong but syntactically valid LookML** → Mitigation: only emit LookML for objects that pass deterministic classification with high confidence; route everything else to the unsupported report or assisted-mode decision request.
- **Risk: LLM hallucination introduces fabricated SQL** → Mitigation: all LLM-suggested SQL is validated against a deterministic parse before emission; on validation failure the field becomes `needs_human_review`. No LLM-only path emits final LookML.
- **Risk: Fanout-prone joins produce incorrect aggregations** → Mitigation: detect join cardinality where Tableau metadata permits; when unknown, mark affected measures as `needs_human_review` in assisted mode or document and skip in auto mode. Automatic remediation is explicitly out of scope.
- **Risk: Stable ID collisions on similarly named fields across scopes** → Mitigation: include parent scope ID in the hash input; tests cover collision scenarios with deliberately ambiguous names.
- **Risk: OpenAI API costs, latency, or outages** → Mitigation: `temperature: 0` with bounded retries; on retry exhaustion the workflow records a warning and the affected item becomes `needs_human_review`. Deterministic paths function without API access.
- **Risk: Sensitive metadata leaking into prompts, logs, or reports** → Mitigation: explicit redaction step + validation gate that fails the run if known-sensitive fields are detected in any output file or recorded prompt. Allowlist approach (only known-safe fields pass through) rather than denylist.
- **Risk: Snapshot tests becoming brittle** → Mitigation: snapshot only stable, semantically meaningful output (LookML, semantic graph JSON, sorted decision-log fields). Exclude timestamps and run IDs from snapshots; substitute placeholders.
- **Trade-off: Strict TDD slows the first commit** → Accepted. The proposal mandates RED → GREEN → REFACTOR. Test infrastructure (fixtures, snapshot harness, OpenAI mock) is built first so subsequent behaviors have low marginal test cost.
- **Trade-off: Pydantic + NetworkX + LangGraph adds dependency footprint** → Accepted. Each is the documented or de facto standard for its role and reduces custom infrastructure.

## Migration Plan

This is a greenfield POC with no production deployment or rollback. Local install only:

1. Add `pyproject.toml` with declared dependencies (`pydantic`, `networkx`, `pyyaml`, `typer`, `openai`, `langgraph`, `pytest`, `pytest-regressions`).
2. Build modules and tests in milestone order from the input document: ingestion → inventory → semantic model → classification → calculations → decisions → LookML → reports → validation → workflow → LLM integration. Each milestone follows RED → GREEN → REFACTOR per behavior.
3. After Milestone 6, run the full pipeline against all four fixture files in both auto and assisted modes; verify all required artifacts exist and validation passes.
4. No rollback strategy needed (greenfield, no shared infrastructure).

## Open Questions

- **Tableau version coverage**: Which Tableau workbook XML versions should the POC explicitly claim support for? Recommend documenting versions tested against handcrafted fixtures; defer broader compatibility to a follow-up.
- **OpenAI model selection**: `gpt-4.1` is the default in the example config. Confirm the deployment context (Azure OpenAI vs. OpenAI direct). For the POC, default to OpenAI direct via `OPENAI_API_KEY`; Azure OpenAI support can be added later behind the same provider abstraction.
- **Assisted-mode UX**: The POC uses a file-based pause/resume protocol (`decision_request.json` → user edits → `decision_response.json`). Confirm this is acceptable for the POC vs. needing an interactive prompt. Recommend file-based for testability.
- **Snapshot test framework choice**: `pytest-regressions` vs. `syrupy`. Recommend `pytest-regressions` (smaller surface, well-suited to text/JSON snapshots). Confirm before adding the dependency.
