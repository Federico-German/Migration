# tableau-migrate

A tool for migrating Tableau workbooks (`.twb` / `.twbx`) and data sources (`.tds` / `.tdsx`) to LookML, powered by a LangGraph agent with LLM-driven analysis and code generation.

## Architecture

The migration pipeline is a **LangGraph `StateGraph`** with five nodes:

```
  ┌──────────────────────────────────────────────────────────────────┐
  │                     tableau-migrate pipeline                     │
  └──────────────────────────────────────────────────────────────────┘

  .twb/.twbx + .tds/.tdsx (folder)         Tableau Server (MCP)
       │                                            │
       └──────────────────┬─────────────────────────┘
                          ▼
                    ┌───────────┐
                    │  ingest   │  deterministic XML parse
                    │           │  → raw_inventory
                    │           │  → semantic_graph
                    └─────┬─────┘
                          │
                          ▼
                    ┌───────────┐
                    │  analyze  │  LLM ReAct loop
                    │           │  → EnrichedSemanticModel
                    │           │  → reasoning_log
                    └─────┬─────┘
                          │
                          ▼
                    ┌───────────┐
                    │  decide   │  classify high-risk fields
                    │           │  → decision_log
                    │           │  → unsupported_features
                    └─────┬─────┘
                          │
              ┌───────────┴────────────┐
              │ stop_after = "analyze"?│
              └───────────┬────────────┘
                  yes ◄───┘    │ no
                  │            ▼
                 END     ┌───────────┐
                         │ generate  │  LLM ReAct loop
                         │           │  → .lkml files
                         │           │  → migration_plan
                         └─────┬─────┘
                               │
                               ▼
                         ┌───────────┐
                         │ validate  │  deterministic checks
                         │           │  syntax · duplicates
                         │           │  secrets · audit coverage
                         └─────┬─────┘
                               │
              ┌────────────────┴───────────────────┐
              │  needs_refinement AND retries < 2?  │
              └────────────────┬───────────────────┘
                   yes ◄───────┘    │ no
                    │               ▼
                    │              END
                    │
                    └──────► generate  (refinement loop, max 2 retries)
```

- **ingest** — deterministic XML parsing of `.twb`/`.twbx` and `.tds`/`.tdsx` files; accepts a folder or a single file; builds raw inventory, merges TDS into workbook if both are present, and produces a `NormalizedSemanticLayer` with a `source_type` of `"workbook"`, `"datasource"`, or `"combined"`.
- **analyze** — LLM-driven ReAct loop; enriches fields with LookML types, SQL, labels, confidence scores, and relationships. Deterministically merges `join_relationships` extracted from the Tableau join tree (no LLM call). Produces an `EnrichedSemanticModel` (Pydantic schema).
- **decide** — classifies high-risk fields, logs decisions, flags unsupported features.
- **generate** — LLM-driven ReAct loop; writes `.lkml` files using the enriched model and a curated knowledge base.
- **validate** — deterministic checks (syntax, duplicates, secret-leak detection, audit coverage); triggers refinement if needed.

The LLM is injected via `state["config"]["llm"]` for testability. Tools are scoped per-invocation via closures (no global state).

## Input Files

tableau-migrate accepts two types of Tableau source files:

| Extension | Type | Contents |
|---|---|---|
| `.twb` / `.twbx` | Workbook | Dashboards, worksheets, embedded or referenced datasources |
| `.tds` / `.tdsx` | Data Source | Connection details, field aliases, calculated fields, custom formatting, hierarchies |

### Recommended: folder-based input

Point the tool at a **folder** containing both file types. It will discover them automatically and produce the richest possible semantic layer:

```
input/
  sales_report.twb      ← dashboards & worksheets
  sales_data.tds        ← full field definitions & metadata
```

```bash
tableau-migrate migrate input/ --target lookml --output out/
```

The ingest phase matches TDS datasources to workbook stubs by **caption** and merges field definitions, producing a `NormalizedSemanticLayer` with `source_type: "combined"`.

### Single-file input (backward compatible)

Passing a single `.twb`/`.twbx` file continues to work as before:

```bash
tableau-migrate migrate input.twb --target lookml --output out/
```

### Missing file warnings

If only one file type is present, the tool proceeds with a warning:

| Scenario | `source_type` | Warning |
|---|---|---|
| TWB + TDS | `combined` | — |
| TWB only | `workbook` | No `.tds`/`.tdsx` found — field metadata may be incomplete |
| TDS only | `datasource` | No `.twb`/`.twbx` found — no worksheets or dashboards |

## Installation & Setup

Requires **Python ≥ 3.12** and **Node.js ≥ 20** (for the web UI).

### 1. Create and activate a Python virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

> On Windows use `.venv\Scripts\activate` instead.

### 2. Install Python dependencies

```bash
pip install -e ".[dev]"
```

### 3. Set up environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in your API key:

| Variable | Required when | Description |
|---|---|---|
| `OPENAI_API_KEY` | `llm.provider: openai` (default) | OpenAI API key. Never logged or emitted to any output file. |
| `ANTHROPIC_API_KEY` | `llm.provider: anthropic` | Anthropic API key. Never logged or emitted to any output file. |

Only the key for your configured provider is required. See `config.yaml` to switch providers.

### 4. Install Node.js dependencies (UI)

```bash
cd ui && npm install && cd ..
```

> If you use nvm, run `nvm use` inside `ui/` first — `.nvmrc` pins Node 20.

### 5. Start the backend

```bash
make serve
```

This is a shortcut for:

```bash
tableau-migrate serve --output-dir ./output
```

The FastAPI server starts on **http://localhost:8000**.

**Available parameters:**

| Parameter | Default | Description |
|---|---|---|
| `--output-dir` | *(required)* | Directory where migration run outputs are stored |
| `--port` | `8000` | Port to listen on |
| `--open` | `false` | Open the browser automatically on startup |
| `--config` | *(none)* | Path to a `config.yaml` to use as the server-wide LLM default |

**Examples:**

```bash
# Custom port
tableau-migrate serve --output-dir ./output --port 9000

# Open browser automatically
tableau-migrate serve --output-dir ./output --open

# Use a config file as server-wide LLM default
tableau-migrate serve --output-dir ./output --config config.yaml

# All options combined
tableau-migrate serve --output-dir ./output --port 9000 --open --config config.yaml
```

> When `--config` is supplied, its `llm` settings apply to every run. Per-request config (sent in `POST /api/migrations`) takes precedence over this default.

### 6. Start the frontend

Open a **second terminal** and run:

```bash
make ui-dev
```

The Next.js dev server starts on **http://localhost:3000** and proxies `/api` and `/ws` to `:8000`.

Open **http://localhost:3000** in your browser.

## CLI Usage

### analyze — ingest, analyze, and decide phases; no LookML generated

```bash
# Single workbook file
tableau-migrate analyze <input.twb> --output <dir>

# Folder containing TWB + TDS (recommended)
tableau-migrate analyze <input-folder/> --output <dir>

# Enable verbose debug logging
tableau-migrate analyze <input.twb> --output <dir> --debug
```

Runs the graph through `ingest → analyze → decide`, then writes:
- `<dir>/inventory.json`
- `<dir>/normalized_semantic_model.json`
- `<dir>/semantic_graph.json`
- `<dir>/reasoning_log.json` (when LLM calls were made)
- `<dir>/reports/decision_log.md`
- `<dir>/reports/unsupported_features.md`
- `<dir>/reports/migration_report.md`
- `<dir>/reports/warnings.md`
- `<dir>/reports/field_mapping.csv`
- `<dir>/reports/validation_report.md` (placeholder)
- `<dir>/logs/run_<id>.jsonl`

### migrate — full pipeline

Three **input modes** control where workbook data comes from:

| `--input-mode` | Description |
|---|---|
| `offline` (default) | Reads from a local `.twb`/`.twbx` file or folder |
| `live` | Connects to a live Tableau Server via MCP |
| `both` | Local file/folder + live Tableau Server |

**Auto mode** (no human input required):
```bash
# Single workbook file
tableau-migrate migrate <input.twb> --target lookml --mode auto --output <dir>

# Folder with workbook + data source (richer semantic layer)
tableau-migrate migrate <input-folder/> --target lookml --mode auto --output <dir>

# Enable verbose debug logging
tableau-migrate migrate <input.twb> --target lookml --output <dir> --debug
```

**Assisted mode** (pauses for human decisions on low-confidence fields):
```bash
tableau-migrate migrate <input-folder/> --target lookml --mode assisted --output <dir>
```

If paused (exit code 2), pending decision requests are written under `<dir>/decisions/pending/`.
Resume by supplying responses and re-running; the LangGraph checkpoint restores execution state.

**Live / Tableau Server mode:**
```bash
tableau-migrate migrate --input-mode live \
  --server https://your-server \
  --pat-name <pat> --pat-value <value> \
  --target lookml --output <dir>
```

Optional config file override:
```bash
tableau-migrate migrate <input.twb> --target lookml --output <dir> --config config.yaml
```

### validate — validate a migration output directory

```bash
tableau-migrate validate <dir>
```

Writes `<dir>/reports/validation_report.md`.

### serve — start the FastAPI backend

```bash
tableau-migrate serve --output-dir ./output
# or: make serve
```

Use `--port`, `--open`, and `--config` to customise:
```bash
tableau-migrate serve --output-dir ./output --port 9000 --open

# Use a config file as server-wide default for all migration runs
tableau-migrate serve --output-dir ./output --config config.yaml
```

When `--config` is supplied, its `llm` settings apply to every run. Per-request config (sent in the `POST /api/migrations` `config` field) takes precedence over the server default.

## Exit Codes

| Code | Meaning |
|---|---|
| 0 | Success |
| 2 | Paused for decision (assisted mode) |
| 3 | Configuration error (e.g. unsupported `--target` or `--input-mode`) |
| 4 | Ingestion / parse error |
| 5 | Validation failure |

## Pipeline Execution

Both the CLI and the web API share a **single execution path** via `src/tableau_migrate/pipeline.py:run_pipeline()`. This function:

- Builds `initial_state` once
- Invokes the graph via `graph.stream()` and accumulates `final_state`
- Writes `events.jsonl` (consumed by the WebSocket) and `logs/run_<id>.jsonl` (detailed `RunLogger` output)
- Manages `.running` / `.complete` / `.failed` status markers
- Calls `write_run_artifacts()` on success

The CLI `migrate` and `analyze` commands are thin wrappers; the API route schedules `run_pipeline()` via `asyncio.to_thread`.

## Output Artifacts

A successful `migrate` run produces:

```
<output>/
  inventory.json
  normalized_semantic_model.json
  semantic_graph.json
  reasoning_log.json            (only when LLM calls were made)
  events.jsonl
  lookml/
    models/migrated.model.lkml     ← includes join: blocks for multi-table sources
    views/*.view.lkml              ← one file per table when datasource has joins
  reports/
    migration_report.md
    decision_log.md
    field_mapping.csv
    unsupported_features.md
    warnings.md
    validation_report.md
  llm/
    llm_audit_log.json        (only when LLM calls were made)
  logs/
    run_<id>.jsonl            (detailed RunLogger output)
```

## Web UI

tableau-migrate includes a Next.js web UI for uploading workbooks, monitoring live migration progress, and exploring results interactively.

### Start the full stack

Run in two terminals:

```bash
# Terminal 1 — FastAPI backend (port 8000)
make serve

# Terminal 2 — Next.js UI (port 3000, proxies /api and /ws to :8000)
make ui-dev
```

Then open `http://localhost:3000` in your browser.

### Build the frontend

```bash
make ui-build   # outputs to ui/.next/
```

### API endpoints

The FastAPI backend exposes:

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/migrations` | Upload a `.twb`/`.twbx` and start a new migration run (optional `datasource_file` for `.tds`/`.tdsx`) |
| `GET` | `/api/migrations` | List all migration runs |
| `GET` | `/api/migrations/{id}/graph` | Semantic graph JSON |
| `GET` | `/api/migrations/{id}/model` | Normalized semantic model JSON |
| `GET` | `/api/migrations/{id}/lookml` | Generated `.lkml` file contents |
| `GET` | `/api/migrations/{id}/reports` | All report files (markdown, CSV) |
| `GET` | `/api/migrations/{id}/reasoning` | LLM reasoning log |
| `PUT` | `/api/migrations/{id}/fields/{name}` | Update a field's LookML type in the semantic model |
| `POST` | `/api/migrations/{id}/decisions` | Submit a human decision |
| `WS` | `/ws/migrate/{id}` | WebSocket stream of live pipeline events |
| `GET` | `/api/migrations/{id}/review-summary` | Summary of fields needing human review (counts + list) |
| `GET` | `/api/migrations/{id}/fields/{name}/context` | Full context for a specific field (formula, SQL, confidence, generated LookML) |
| `PUT` | `/api/migrations/{id}/fields/{name}/accept` | Save a human-accepted LookML override for a field |
| `GET` | `/api/migrations/{id}/overrides` | List all saved field overrides for a run |
| `POST` | `/api/migrations/{id}/apply-overrides` | Patch `.lkml` files on disk with all saved overrides |

## Interactive Review Workflow

After a migration run completes, fields flagged as `needs_human_review` (low confidence or high migration risk) can be reviewed and corrected without re-running the pipeline.

### Workflow

1. **Inspect the review summary** — `GET /api/migrations/{id}/review-summary` returns total field counts, how many were auto-translated, and a list of fields still needing review.
2. **Load field context** — `GET /api/migrations/{id}/fields/{view.field}/context` returns the original Tableau formula, inferred SQL, LookML type, confidence score, reasoning, and the current generated LookML block.
3. **Accept or correct a field** — `PUT /api/migrations/{id}/fields/{view.field}/accept` saves an override entry (the corrected LookML block) to `overrides.json` inside the run directory. No `.lkml` files are modified yet.
4. **Apply all overrides** — `POST /api/migrations/{id}/apply-overrides` patches the `.lkml` files on disk with every saved override, replacing the auto-generated block for each accepted field.
5. **Inspect saved overrides** — `GET /api/migrations/{id}/overrides` lists all accepted overrides at any time.

Override entries are stored as `FieldOverrideEntry` records in `<run-dir>/overrides.json` (fields: `field`, `view`, `lookml`, `accepted_at`). Applying overrides is idempotent — re-running `apply-overrides` re-patches the same fields.

The web UI exposes this workflow via the `useFieldReview` hook and the `/explore/[id]` tabbed explorer.

## Documentation

| Document | Description |
|---|---|
| [`docs/AUDIT_AND_SAFETY.md`](docs/AUDIT_AND_SAFETY.md) | Redaction policy, audit-record schema, validation gates |
| [`docs/SUPPORTED_CALCULATIONS.md`](docs/SUPPORTED_CALCULATIONS.md) | Every Tableau formula pattern the tool can translate |
| [`docs/IMPROVEMENTS_FROM_V1.md`](docs/IMPROVEMENTS_FROM_V1.md) | Proposed improvements ported from the v1 codebase |

## Audit and Safety

See [`docs/AUDIT_AND_SAFETY.md`](docs/AUDIT_AND_SAFETY.md) for full details. Key properties:

- Sensitive field keys (`password`, `token`, `api_key`, `server`, etc.) are stripped before any LLM call.
- Every LLM call appends a record to `llm/llm_audit_log.json` (provider, model, decision, confidence, reasoning — never raw secrets).
- LLM output is always treated as an unverified suggestion; deterministic validators act as safety gates.
- Validation checks for secret leaks in every report file before marking a run as passed.

## Testing

```bash
make test              # all tests
make test-ci           # exclude llm-marked tests (no API key required)
make test-unit         # unit tests only
make test-integration  # integration tests only (uses fixture .twb files)
```

Test markers:

| Marker | Description |
|---|---|
| `unit` | Fast, no network, no LLM |
| `integration` | End-to-end using fixture files |
| `llm` | Calls a real LLM API (requires `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`) |

The `ui/e2e/` directory contains Playwright browser tests for the web UI (`migration-flow.spec.ts`, `edge-case-twbx.spec.ts`).

## Multi-table Datasource Splitting

When a Tableau datasource contains a **join tree** (multiple physical tables joined together), `tableau-migrate` deterministically splits it into one `NormalizedDatasource` per physical table — no LLM calls involved.

### How it works

1. **Extraction** — `_extract_joins()` recursively flattens the Tableau `<relation type='join'>` XML tree into a flat list of `JoinInventory` edges. `_extract_cols_map()` reads the `<cols>` element to build a display-name → table-name ownership map.
2. **Normalization** — `_split_by_joins()` assigns each field to its owning table using three-tier resolution:
   - **Tier 1** — `cols_map` (display label → table)
   - **Tier 2** — bracket-qualified name `[Table].[Field]`
   - **Tier 3** — fallback to primary table (with warning)
3. **Join relationships** — `NormalizedJoinRelationship` objects are produced with transformed ON clauses (`[Table].[Field]` → `${view.field}`) and merged into the semantic layer.
4. **LookML output** — each split table becomes its own `.view.lkml` file; the model file gets `join:` blocks with `type:`, `relationship:`, and `sql_on:` inside the correct `explore:`.

### Single-table datasources

Datasources with no join tree are unaffected — they produce exactly one view file as before, with no join blocks in the model.

## Out-of-scope Features

The following Tableau constructs are **not migrated to LookML** and will be documented in `reports/unsupported_features.md`:

- Table calculations (`WINDOW_SUM`, `RUNNING_TOTAL`, `RANK`, `INDEX`, etc.)
- Nested LOD expressions (`{FIXED [A] : AVG({FIXED [B] : SUM([C])})}`)
- Set actions and set-based filters
- Custom SQL data sources requiring manual review
- Cross-datasource joins
- `dbt` as a migration target

### LOD Expression Support

Simple LOD expressions are supported via the LLM-assisted analyze phase (see `docs/SUPPORTED_CALCULATIONS.md` for details):

| Variant | Support Level |
|---|---|
| `{FIXED ...}` | LLM-assisted — generates derived table view + explore join |
| `{INCLUDE ...}` | Best-effort LLM-assisted — human review recommended |
| `{EXCLUDE ...}` | Best-effort LLM-assisted — human review recommended |
| Nested LODs | Unsupported — flagged for manual review |

### Parameter Support

Tableau parameters are extracted, classified, and rendered as LookML `parameter:` blocks with correct types and allowed values. Parameter-driven bin dimensions are rendered with Liquid templating (`{% parameter ... %}`).

## Sample Config (`config.yaml`)

```yaml
mode: auto                    # auto | assisted
confidence_threshold: 0.75    # 0.0–1.0
naming:
  case: snake_case
  preserve_labels: true
defaults:
  unsupported_behavior: document_only
  ambiguous_field_behavior: mark_needs_review
  divide_by_zero_behavior: nullif
lookml:
  model_name: migrated
  connection_name: placeholder_connection
llm:
  provider: openai              # openai | anthropic
  model: gpt-4.1               # default: gpt-4.1 (openai) or claude-sonnet-4-20250514 (anthropic)
  temperature: 0
  max_retries: 3
  timeout_seconds: 60
```

All keys are optional — defaults are applied for any missing values. When `model` is omitted, the default for the selected provider is used automatically.

### Switching to Anthropic

```yaml
llm:
  provider: anthropic
```

Requires `ANTHROPIC_API_KEY` in your environment. The `model` key defaults to `claude-sonnet-4-20250514` when omitted.
