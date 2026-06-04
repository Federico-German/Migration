<!--
TDD is mandatory and non-negotiable. For every specified behavior, tests must be written first and must fail before implementation begins. Implementation may only proceed after the failing test exists. After tests pass, refactor is required while keeping the test suite green. The task list must explicitly sequence work as RED tests, GREEN implementation, and REFACTOR cleanup for each behavior. No implementation task may appear before its corresponding test task.

Every implementation area follows: RED test task → GREEN implementation task → REFACTOR task.
-->

## 1. Project setup

- [x] 1.1 Create `pyproject.toml` declaring runtime deps (`pydantic`, `networkx`, `pyyaml`, `typer`, `openai`, `langgraph`) and dev deps (`pytest`, `pytest-regressions`, `pytest-cov`)
- [x] 1.2 Create source tree `src/tableau_migrate/{ingestion,tableau_parser,inventory,semantic,classification,calculations,decisions,llm,lookml,reporting,validation,workflow}/__init__.py` and `cli.py`
- [x] 1.3 Create test tree `tests/{unit,integration,snapshots,fixtures}/` and add `tests/conftest.py` with shared fixtures and an OpenAI-mock fixture that fails the test if called from a deterministic stage
- [x] 1.4 Author handcrafted minimal Tableau XML fixtures: `tests/fixtures/simple_workbook.twb`, `simple_packaged_workbook.twbx`, `workbook_with_calculations.twb`, `workbook_with_unsupported_features.twb`
- [x] 1.5 Wire `pytest` configuration (`pytest.ini` or `pyproject.toml [tool.pytest.ini_options]`): set `testpaths`, `addopts = -ra --strict-markers`, register markers (`unit`, `integration`, `llm`)
- [x] 1.6 Add a `make test` / `task test` (or equivalent) entrypoint and a CI smoke command that runs `pytest -m "not llm"` so deterministic suite runs without `OPENAI_API_KEY`

## 2. Configuration (capability: configuration)

- [x] 2.1 RED: write failing test that loading no config yields the documented defaults (mode/target/threshold/naming/defaults/lookml/llm)
- [x] 2.2 RED: write failing test that a YAML config overrides defaults while leaving unspecified values at defaults
- [x] 2.3 RED: write failing test that invalid types (e.g., `confidence_threshold: "high"`) return a structured error
- [x] 2.4 RED: write failing test that out-of-range `confidence_threshold` returns a structured error
- [x] 2.5 RED: write failing test that `llm.provider` other than `openai` is rejected with a structured error
- [x] 2.6 RED: write failing test that missing `OPENAI_API_KEY` when LLM features are required returns `MissingCredentialsError`
- [x] 2.7 RED: write failing test that deterministic-only runs succeed without `OPENAI_API_KEY`
- [x] 2.8 RED: write failing test that configuration loading does not invoke any OpenAI provider method
- [x] 2.9 GREEN: implement `tableau_migrate/config.py` Pydantic models, `load_config(path | None)`, default constants, and credential validation gated by `requires_llm` flag
- [x] 2.10 REFACTOR: consolidate default-value definitions into a single source, extract validation helpers, ensure error messages name offending keys

## 3. Ingestion and Tableau parsing (capability: tableau-ingestion)

- [x] 3.1 RED: write failing test that a valid `.twb` path returns a parsed document object
- [x] 3.2 RED: write failing test that a valid `.twbx` path extracts the archive and returns the parsed inner `.twb` as a document object
- [x] 3.3 RED: write failing test that an unsupported file extension returns `UnsupportedFileTypeError`
- [x] 3.4 RED: write failing test that malformed XML returns `TableauParseError` without raising
- [x] 3.5 RED: write failing test that a `.twbx` archive without a `.twb` returns `MissingWorkbookError`
- [x] 3.6 RED: write failing test that two parses of the same fixture produce structurally equal documents
- [x] 3.7 RED: write failing test that asserts ingestion never invokes the OpenAI mock
- [x] 3.8 GREEN: implement `ingestion/loader.py` (`.twb`/`.twbx` resolution + zip extraction to a temp dir) and `tableau_parser/parser.py` (XML parse to typed document)
- [x] 3.9 REFACTOR: separate file-resolution from parsing concerns, ensure temp resources are cleaned up via context managers

## 4. Workbook inventory extraction (capability: workbook-inventory)

- [x] 4.1 RED: write failing tests asserting that dashboards, worksheets, and data sources appear in the inventory for `simple_workbook.twb`
- [x] 4.2 RED: write failing tests that calculated fields' formula text and dependencies are extracted
- [x] 4.3 RED: write failing tests that field-to-worksheet and worksheet-to-dashboard usage edges are recorded
- [x] 4.4 RED: write failing tests that missing optional metadata produces structured warnings without failing
- [x] 4.5 RED: write failing test that inventory extraction is deterministic across two runs
- [x] 4.6 RED: write failing test that inventory extraction does not invoke the OpenAI mock
- [x] 4.7 RED: write an integration test against `simple_packaged_workbook.twbx` covering end-to-end ingestion + inventory
- [x] 4.8 GREEN: implement `inventory/extractor.py` Pydantic models (`WorkbookInventory`, `DashboardInventory`, `WorksheetInventory`, `DatasourceInventory`, `TableInventory`, `FieldInventory`, `CalculatedFieldInventory`, `ParameterInventory`, `FilterInventory`) and extraction passes
- [x] 4.9 REFACTOR: split per-object-type extractors into focused functions, ensure usage-edge construction is reused between worksheets and dashboards

## 5. Normalization & stable IDs (capability: semantic-model — normalization half)

- [x] 5.1 RED: write failing test that every normalized object receives a typed-prefix stable ID
- [x] 5.2 RED: write failing test that display names containing spaces/special chars become valid `snake_case` identifiers
- [x] 5.3 RED: write failing test that original Tableau display names are preserved on a `label` field
- [x] 5.4 RED: write failing test that two fields normalizing to the same identifier resolve deterministically with `_2`, `_3`, ... suffixes
- [x] 5.5 RED: write failing test that the same inventory normalized twice yields identical IDs and identifiers
- [x] 5.6 RED: write failing test that missing optional metadata records a warning but continues normalization
- [x] 5.7 RED: write failing test that normalization does not invoke the OpenAI mock
- [x] 5.8 GREEN: implement `semantic/normalize.py` (Pydantic `NormalizedWorkbook` and sub-models, `generate_id`, `normalize_identifier`, collision resolver)
- [x] 5.9 REFACTOR: extract the SHA-256 ID generator and the snake_case normalizer into pure helper modules with their own focused tests

## 6. Semantic graph (capability: semantic-model — graph half)

- [x] 6.1 RED: write failing test that all required node types exist for a normalized workbook
- [x] 6.2 RED: write failing test that `dashboard_contains_worksheet` edges are present where dashboards contain worksheets
- [x] 6.3 RED: write failing test that `worksheet_uses_field` edges are present where worksheets reference fields
- [x] 6.4 RED: write failing test that `calculated_field_depends_on_field` edges are present for calculated-field references
- [x] 6.5 RED: write failing snapshot test that graph JSON serializes to a stable shape (nodes + edges arrays)
- [x] 6.6 RED: write failing test that two graph builds on identical input produce byte-identical JSON
- [x] 6.7 RED: write failing test that semantic-graph build does not invoke the OpenAI mock
- [x] 6.8 GREEN: implement `semantic/graph.py` (`SemanticGraph`, `SemanticNode`, `SemanticEdge`, `build_graph(normalized)`, `to_json(sorted=True)`) backed by NetworkX
- [x] 6.9 REFACTOR: hide the NetworkX dependency behind the `SemanticGraph` wrapper so call sites do not import NetworkX directly

## 7. Field classification (capability: field-classification)

- [x] 7.1 RED: write failing tests covering: numeric aggregated → `measure`, string → `dimension`, date → `date_dimension_group`, parameter → `parameter`
- [x] 7.2 RED: write failing test that unsupported/ambiguous calculations map to `unsupported` or `needs_human_review`
- [x] 7.3 RED: write failing test that every classification result carries `confidence` in `[0.0, 1.0]` and a non-empty `reason`
- [x] 7.4 RED: write failing test that deterministic classifications never invoke the OpenAI mock
- [x] 7.5 RED: write failing test that ambiguous fields with LLM disabled fall back to `needs_human_review` without calling OpenAI
- [x] 7.6 RED: write failing test that ambiguous fields with LLM enabled invoke OpenAI through the provider abstraction and record `provider`/`model`/confidence in the resulting decision
- [x] 7.7 GREEN: implement `classification/rules.py` deterministic rule engine and `classification/llm_escalation.py` LLM-assisted fallback (using mocked provider)
- [x] 7.8 REFACTOR: separate rule definitions (data) from rule evaluation (logic) so new rules can be added without changing the engine

## 8. Calculation translation (capability: calculation-translation)

- [x] 8.1 RED: write failing test that `SUM([Profit]) / SUM([Sales])` produces a SQL candidate using `NULLIF` for denominator protection
- [x] 8.2 RED: write failing tests for simple row-level arithmetic and simple string concatenation translations
- [x] 8.3 RED: write failing test for basic non-nested `IF/THEN/ELSE` → `CASE WHEN ... END`
- [x] 8.4 RED: write failing tests that table-calculation functions (`WINDOW_SUM`, `RUNNING_TOTAL`, `RANK`, `INDEX`) are marked `unsupported`/`needs_human_review`
- [x] 8.5 RED: write failing test that `{FIXED}`/`{INCLUDE}`/`{EXCLUDE}` LOD expressions are detected and marked high-risk
- [x] 8.6 RED: write failing test that unsupported calculations never produce LookML output
- [x] 8.7 RED: write failing test that an LLM-suggested translation for a table calculation still results in `needs_human_review`, with the suggestion recorded for inspection
- [x] 8.8 RED: write failing test that malformed LLM SQL output falls back to `needs_human_review` with a recorded warning
- [x] 8.9 GREEN: implement `calculations/parser.py` (Tableau formula tokenizer + AST), `calculations/translator.py` (AST → SQL/LookML candidates), and `calculations/validator.py` (deterministic SQL-subset validator)
- [x] 8.10 REFACTOR: extract AST node types into a typed hierarchy, route every translation candidate (deterministic or LLM-suggested) through the same validator

## 9. Migration decisions: auto + assisted (capability: migration-decisions)

- [x] 9.1 RED: write failing test that high-confidence auto decisions proceed without pause and produce decision-log entries with all required fields
- [x] 9.2 RED: write failing test that low-confidence auto decisions apply the configured default behavior and record warnings
- [x] 9.3 RED: write failing test that an auto-mode workflow never enters a paused-for-decision state
- [x] 9.4 RED: write failing test that assisted mode emits a `DecisionRequest` with `decision_id`, `object_id`, `object_name`, `reason`, `confidence`, and a non-empty `options` array with at least one `recommended: true`
- [x] 9.5 RED: write failing test that a `DecisionResponse` is applied, the decision is recorded with `source: human`, and the workflow resumes
- [x] 9.6 RED: write failing test that the final decision log of an assisted-mode run contains both auto and human entries with a `source` field distinguishing them
- [x] 9.7 RED: write failing test that LLM-assisted decision-log entries carry `provider: openai`, `model`, `input_summary`, `output_summary`, while deterministic ones carry `provider: null`
- [x] 9.8 RED: write failing test that every unsupported feature creates an entry with `feature_type`, `source_object_id`, `reason`, `recommended_next_action`
- [x] 9.9 GREEN: implement `decisions/engine.py` (Pydantic `MigrationDecision`, `DecisionRequest`, `DecisionResponse`, decision log writer), policy router for auto/assisted modes, and unsupported-feature tracker
- [x] 9.10 REFACTOR: factor pause/resume state persistence into a separate `decisions/state_store.py` so workflow orchestration consumes a clean interface

## 10. LookML generation (capability: lookml-generation)

- [x] 10.1 RED: write failing snapshot test that a table-like data source produces a `*.view.lkml` file with `sql_table_name`
- [x] 10.2 RED: write failing snapshot tests that dimension/measure/date fields produce the right LookML block types
- [x] 10.3 RED: write failing snapshot test that a supported `calculated_measure` produces a `measure:` with `sql:` using `${...}` field references and `NULLIF` where appropriate
- [x] 10.4 RED: write failing test that fields classified `unsupported` or `needs_human_review` are not emitted as LookML blocks and instead appear in `unsupported_features.md`
- [x] 10.5 RED: write failing test that every generated LookML object carries the original Tableau display name via `label:` or inline comment
- [x] 10.6 RED: write failing test that the output structure includes `output/lookml/models/migrated.model.lkml` and `output/lookml/views/*.view.lkml`
- [x] 10.7 RED: write failing test that duplicate identifiers either resolve deterministically or fail validation with a clear message
- [x] 10.8 RED: write failing test that LookML generation is byte-identical across two runs on identical input
- [x] 10.9 RED: write failing test that LookML generation never invokes the OpenAI mock
- [x] 10.10 GREEN: implement `lookml/renderer.py` (templates for views, dimensions, measures, dimension groups, model file, explore stubs), `lookml/writer.py` (filesystem layout), and a deterministic identifier resolver
- [x] 10.11 REFACTOR: extract template strings into a single module and ensure the renderer is a pure function from `NormalizedWorkbook + decisions` to `list[LookMLArtifact]`

## 11. OpenAI provider integration (capability: llm-provider)

- [x] 11.1 RED: write failing test that `LLMProvider` is the single entry point and that `OpenAIProvider` is the only enabled implementation when config is `llm.provider: openai`
- [x] 11.2 RED: write failing test that an LLM call uses `temperature: 0` by default at the OpenAI SDK boundary (mocked)
- [x] 11.3 RED: write failing test that the API key is read from `OPENAI_API_KEY` and never appears in any output file or recorded prompt
- [x] 11.4 RED: write failing test that sensitive context fields (passwords, connection strings, server hostnames, user identifiers) are stripped before any LLM call and never appear in recorded prompts
- [x] 11.5 RED: write failing test enforcing an allowlist: only documented fields per call type are included in prompts; unknown fields are dropped
- [x] 11.6 RED: write failing test that every LLM call appends an `LLMAuditRecord` with provider/model/input_summary/output_summary/decision/confidence/reason/`human_review_recommended`
- [x] 11.7 RED: write failing test that audit records contain no secrets
- [x] 11.8 RED: write failing test that unparseable LLM output causes the affected item to fall back to `needs_human_review` with a recorded warning
- [x] 11.9 RED: write failing test that timeouts trigger up to `max_retries` retries with exponential backoff (assert call count and delay schedule on a fake clock)
- [x] 11.10 RED: write failing test that retry exhaustion records a warning and marks the affected item `needs_human_review`
- [x] 11.11 RED: write failing test that an LLM-suggested SQL candidate must pass the deterministic validator before being emitted as LookML; otherwise it is recorded for review and not emitted
- [x] 11.12 GREEN: implement `llm/provider.py` (`LLMProvider` Protocol, `OpenAIProvider`), `llm/redactor.py` (allowlist redaction), `llm/audit.py` (`LLMAuditRecord` writer), retry/timeout logic, and fallback handlers
- [x] 11.13 REFACTOR: ensure the OpenAI SDK is only imported inside `llm/provider.py` so the rest of the codebase remains testable without the SDK installed

## 12. Migration reporting (capability: migration-reporting)

- [x] 12.1 RED: write failing test that a successful run produces every required artifact under the output directory (LookML, all reports, `semantic_graph.json`, `inventory.json`, `normalized_semantic_model.json`)
- [x] 12.2 RED: write failing test that `llm/llm_audit_log.json` is absent when no LLM calls occurred and present (with full records) when they did
- [x] 12.3 RED: write failing test that `field_mapping.csv` rows include `tableau_name`, `normalized_name`, `target_lookml_object`, `classification`, `confidence`, `status`
- [x] 12.4 RED: write failing test that decision-log entries include `reason` and `assumptions`, and that LLM-assisted entries include `provider: openai` and `model`
- [x] 12.5 RED: write failing test that `unsupported_features.md` entries include `feature_type`, `source_object`, `reason`, `recommended_next_action`
- [x] 12.6 RED: write failing test that warnings recorded during a run appear in `migration_report.md` grouped by stage
- [x] 12.7 RED: write failing test that reports never contain redacted sensitive values (parametrize over known-sensitive fixture values)
- [x] 12.8 GREEN: implement `reporting/writers.py` (markdown/CSV/JSON writers for each report), `reporting/summary.py` (aggregated migration summary), and the optional LLM audit log writer
- [x] 12.9 REFACTOR: extract the markdown rendering helpers into a single module so report layout changes happen in one place

## 13. Validation framework (capability: validation-framework)

- [x] 13.1 RED: write failing test that running validation against a complete output directory produces `reports/validation_report.md`
- [x] 13.2 RED: write failing test that a missing required artifact causes validation to fail and the report names the missing path
- [x] 13.3 RED: write failing test that an object present in the normalized model but missing from the graph causes validation to fail
- [x] 13.4 RED: write failing test that a malformed `.lkml` file fails the syntax-sanity check
- [x] 13.5 RED: write failing test that an unsupported field appearing as a LookML block fails validation with a message naming the field and file
- [x] 13.6 RED: write failing test that duplicate normalized identifiers within scope fail validation
- [x] 13.7 RED: write failing test that risky items without a matching decision-log entry fail validation
- [x] 13.8 RED: write failing test that LLM-assisted decisions without a matching audit record fail validation
- [x] 13.9 RED: write failing test that sensitive-pattern matches in any output file fail validation (without echoing the matched value)
- [x] 13.10 RED: write failing test that validation never invokes the OpenAI mock
- [x] 13.11 GREEN: implement `validation/checks.py` (one function per check), `validation/runner.py` (aggregates results, writes report), and a small LookML syntax-sanity parser
- [x] 13.12 REFACTOR: standardize check return types (`ValidationResult { name, status, details }`) so the runner remains generic

## 14. Workflow orchestration (capability: workflow-orchestration)

- [x] 14.1 RED: write failing test that the workflow executes the documented nodes in declared order on a valid input
- [x] 14.2 RED: write failing test that a parsing failure short-circuits all downstream nodes and still writes a validation report referencing the failed stage
- [x] 14.3 RED: write failing test that assisted mode pauses on a decision request, serializes state, and exits with the documented "paused" exit code
- [x] 14.4 RED: write failing test that a follow-up invocation with a matching `DecisionResponse` resumes from saved state without re-running prior deterministic stages
- [x] 14.5 RED: write failing test that auto mode runs every node to completion without ever pausing
- [x] 14.6 RED: write failing test that the workflow state schema exposes `inventory`, `semantic_graph`, `decisions`, `warnings`, `generated_files`, `validation_results`, `llm_audit_records`
- [x] 14.7 RED: write failing test that deterministic nodes never invoke the OpenAI mock (instrument the mock to fail if called from those nodes)
- [x] 14.8 GREEN: implement `workflow/graph.py` using LangGraph (`StateGraph`), `workflow/state.py` (Pydantic `WorkflowState`), pause/resume state store, and node implementations that delegate to the capability modules
- [x] 14.9 REFACTOR: ensure each node is a thin adapter calling a single capability module and that the state schema is the only mutable shared structure

## 15. CLI (capability: cli)

- [x] 15.1 RED: write failing test that `tableau-migrate analyze <input> --output <dir>` writes `inventory.json`, `normalized_semantic_model.json`, and `semantic_graph.json` and does not generate LookML
- [x] 15.2 RED: write failing test that `tableau-migrate migrate <input> --target lookml --mode auto --output <dir>` runs end-to-end and writes all required artifacts
- [x] 15.3 RED: write failing test that `tableau-migrate migrate <input> --target lookml --mode assisted --output <dir>` emits a decision request, writes it under `<dir>/decisions/pending/`, and exits with the documented "paused" exit code
- [x] 15.4 RED: write failing test that `tableau-migrate validate <dir>` produces `reports/validation_report.md`
- [x] 15.5 RED: write failing test that `--output` creates the directory when missing
- [x] 15.6 RED: write failing test that `--config <path>` overrides defaults and unspecified values still fall back
- [x] 15.7 RED: write failing test that `--target dbt` returns a structured error
- [x] 15.8 RED: write failing test that each documented exit code is produced for: success, config error, ingestion error, validation failure, paused-for-decision
- [x] 15.9 GREEN: implement `cli.py` using Typer with the three subcommands, exit-code constants, and wiring to the workflow runner
- [x] 15.10 REFACTOR: extract a `cli/commands/` submodule per subcommand so each subcommand is independently testable

## 16. End-to-end determinism and acceptance

- [x] 16.1 RED: write failing integration test that runs the full auto-mode pipeline against `simple_workbook.twb` twice and asserts byte-identical output (excluding timestamp placeholders)
- [x] 16.2 RED: write failing integration test that runs auto-mode against `workbook_with_calculations.twb` and asserts that supported translations are present and unsupported ones are documented but not emitted as LookML
- [x] 16.3 RED: write failing integration test that runs auto-mode against `workbook_with_unsupported_features.twb` and asserts the unsupported-features report covers every unsupported construct in the fixture
- [x] 16.4 RED: write failing integration test that runs assisted-mode against a fixture with at least one low-confidence field, then completes the run by feeding a `DecisionResponse` and asserts the final artifacts and decision log include both auto and human decisions
- [x] 16.5 RED: write failing integration test that runs the CI suite (`pytest -m "not llm"`) successfully without `OPENAI_API_KEY` set
- [x] 16.6 GREEN: address gaps surfaced by the end-to-end tests inside the responsible capability modules (no new modules added here)
- [x] 16.7 REFACTOR: deduplicate any per-stage glue code into a single end-to-end runner used by both the CLI and integration tests

## 17. Documentation

- [x] 17.1 Add `README.md` covering install, env vars (`OPENAI_API_KEY`), CLI usage for `analyze`/`migrate auto`/`migrate assisted`/`validate`, exit codes, sample outputs, and the explicit list of out-of-scope features
- [x] 17.2 Add `docs/SUPPORTED_CALCULATIONS.md` listing the supported and unsupported Tableau calculation patterns with examples
- [x] 17.3 Add `docs/AUDIT_AND_SAFETY.md` documenting redaction policy, audit-record fields, validation gates, and the LLM-output-is-suggestion-only principle
