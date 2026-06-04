## Why

Organizations migrating from Tableau to a governed semantic layer (Looker / LookML) need to extract reusable metrics and dimensions from existing workbooks, identify risky calculations, and produce auditable target artifacts. A direct one-shot LLM conversion is unsafe: it can silently emit syntactically valid but semantically wrong LookML, and Tableau-specific constructs (LOD expressions, table calculations, fanout-prone joins, visualization-context calculations) cannot be reliably handled without deterministic detection and human review gates. This POC proves that a deterministic extraction-and-normalization pipeline, augmented by OpenAI for narrowly scoped reasoning, can produce reviewable LookML plus a full audit trail.

## What Changes

- Introduce a Python POC, `tableau-migrate`, that ingests Tableau `.twb` and `.twbx` files, builds an intermediate semantic representation, and generates initial LookML alongside auditable migration reports.
- Adopt a deterministic-first pipeline: ingestion → parser → normalized IR → semantic graph → classification → migration decisions → LookML generation → validation → reporting. OpenAI is only invoked for ambiguous classification, documentation, and assisted decisions, never for parsing, normalization, graph construction, validation, or file writing.
- Provide auto mode (records decisions and assumptions, never pauses) and assisted mode (emits structured decision requests when confidence is low, calculations are unsupported/risky, or LLM output is malformed/low-confidence).
- Detect and isolate risky Tableau constructs (table calculations, LOD expressions, fanout-prone measures, visualization-context calculations) and refuse to emit them as production LookML.
- Produce a complete artifact set per run: LookML project (model + views), `semantic_graph.json`, `inventory.json`, `normalized_semantic_model.json`, field mapping CSV, decision log, unsupported feature report, warnings, migration summary, validation report, and an optional LLM audit log.
- Enforce TDD: every specified behavior follows RED → GREEN → REFACTOR; no implementation task may appear before its corresponding test task.
- Constrain LLM provider to OpenAI for this POC, behind a provider abstraction. Default `temperature: 0`. API key from `OPENAI_API_KEY`. Sensitive metadata redacted before any request. Malformed or failed LLM output falls back to `needs_human_review`.

## Capabilities

### New Capabilities

- `tableau-ingestion`: Accept `.twb` and `.twbx` files, extract the embedded workbook XML from packaged files, and parse Tableau XML into a structured representation, with structured errors for unsupported, malformed, or empty inputs.
- `workbook-inventory`: Extract a normalized inventory of workbook contents (dashboards, worksheets, data sources, connections, tables, fields, calculated fields, parameters, filters, joins/relationships, and field/worksheet usage edges), tolerating missing optional metadata with warnings.
- `semantic-model`: Convert raw Tableau metadata into a normalized intermediate representation with stable IDs and normalized identifiers, then build a deterministic, JSON-serializable semantic graph of workbooks, dashboards, worksheets, data sources, tables, fields, calculated fields, parameters, filters, and their dependency edges.
- `field-classification`: Classify fields into migration categories (dimension, measure, date dimension group, calculated dimension, calculated measure, parameter, filter, unsupported, needs human review) with confidence scores and reasons; rely on deterministic rules first and only escalate to OpenAI for genuinely ambiguous cases when LLM features are enabled.
- `calculation-translation`: Detect and translate a limited subset of Tableau calculated fields (simple arithmetic, simple string concatenation, simple date truncation, simple aggregate ratios with `NULLIF` denominator protection, basic `IF/THEN/ELSE`), and mark table calculations, complex LOD expressions, and visualization-context calculations as unsupported or high-risk without emitting LookML for them.
- `migration-decisions`: Provide auto mode (default policies, no pause, full decision log) and assisted mode (structured decision requests with clear options, pause/resume) with a unified decision log that captures object identity, decision, confidence, reason, assumptions, run ID/timestamp, human-review recommendation, and provider/model when LLM-assisted.
- `lookml-generation`: Generate initial LookML for supported objects only (model file, view files, dimensions, measures, date dimension groups, supported calculated measures with SQL candidates), organize output into a project-like folder structure, preserve traceability to original Tableau names via labels or comments, and refuse to emit unsupported items as valid LookML.
- `migration-reporting`: Produce auditable migration artifacts per run: migration summary, field mapping CSV, decision log, unsupported features report, warnings, validation report, semantic graph JSON, inventory JSON, normalized semantic model JSON, and an optional LLM audit log (no secrets).
- `validation-framework`: Run pass/fail checks on generated artifacts: required files exist, semantic graph completeness, LookML syntax sanity, no unsupported calculations emitted as valid LookML, no duplicate normalized identifiers in scope, required decision records exist for risky items, LLM-assisted outputs have audit records, sensitive metadata absent from outputs and prompts.
- `workflow-orchestration`: Structure processing as a LangGraph-compatible workflow with explicit nodes (`load_input`, `parse_tableau`, `extract_inventory`, `normalize_metadata`, `build_semantic_graph`, `classify_fields`, `translate_calculations`, `detect_risks`, `resolve_decisions`, `generate_lookml`, `generate_reports`, `run_validation`), short-circuit on upstream failure, pause/resume in assisted mode, and a state schema that includes inventory, graph, decisions, warnings, generated files, validation results, and LLM audit records.
- `llm-provider`: Provide a provider abstraction with OpenAI as the only enabled provider for the POC. Read `OPENAI_API_KEY` from environment, default `temperature: 0`, redact sensitive connection metadata before requests, treat outputs as suggestions only, record provider/model/input summary/output summary/decision/confidence/reason/human-review flag in the decision log, fall back to `needs_human_review` on malformed output, and surface warnings on timeout or retry exhaustion.
- `cli`: Expose `tableau-migrate` commands for `analyze`, `migrate` (with `--target lookml`, `--mode auto|assisted`), and `validate`, with an `--output` directory parameter and structured exit on configuration errors.
- `configuration`: Load a YAML config file with documented defaults (mode, target, confidence threshold, naming policy, default behaviors for unsupported/ambiguous/divide-by-zero, LookML model/connection name, LLM provider/model/temperature/retries/timeout), reject providers other than `openai` for this POC, and return a structured error on invalid config or missing required credentials.

### Modified Capabilities

<!-- No existing capabilities. This is a greenfield POC. -->

## Impact

- New Python package `tableau_migrate` under `src/`, with submodules matching the capabilities: `ingestion`, `tableau_parser`, `inventory`, `semantic`, `classification`, `calculations`, `decisions`, `llm`, `lookml`, `reporting`, `validation`, `workflow`, and `cli`.
- New test tree under `tests/` with `unit/`, `integration/`, `snapshots/`, and `fixtures/` (handcrafted minimal `.twb` files plus one realistic workbook and one `.twbx`).
- New runtime dependencies: `pydantic` (typed schemas), `networkx` (graph), `pyyaml` (config), `typer` (CLI), `openai` (LLM SDK), `langgraph` (workflow), plus dev deps `pytest`, `pytest-regressions` or `syrupy` (snapshots), `pytest-cov`.
- New environment dependency: `OPENAI_API_KEY` for any run that exercises LLM-assisted classification, decisioning, or documentation. Deterministic paths run without it.
- No changes to existing systems; this is a greenfield POC. Future targets (dbt Semantic Layer, Cube, MetricFlow, custom semantic YAML) are out of scope but the intermediate representation is designed to support them.
- Out of scope for this POC: full Tableau-to-Looker parity, dashboard visual recreation, Tableau Server/Cloud integration, Looker API deployment, live result-set validation, full coverage of Tableau calculation/LOD/table-calculation syntax, permissions migration, production UI, enterprise auth, multi-tenant SaaS, dashboard actions, visual formatting, extract migration, automatic fanout remediation.
