# tableau-migrate User Manual

This manual covers everything you need to run a migration, interpret the results, and handle fields that need human attention. It is written for both first-time users and engineers who want to understand what the tool produces.

---

## Table of Contents

1. [What the Tool Does](#1-what-the-tool-does)
2. [Prerequisites and Setup](#2-prerequisites-and-setup)
3. [Preparing Your Input Files](#3-preparing-your-input-files)
4. [Running a Migration — Web UI](#4-running-a-migration--web-ui)
5. [Running a Migration — CLI](#5-running-a-migration--cli)
6. [Monitoring Pipeline Progress](#6-monitoring-pipeline-progress)
7. [Exploring the Results](#7-exploring-the-results)
8. [Reviewing and Correcting Fields](#8-reviewing-and-correcting-fields)
9. [Understanding the Output Files](#9-understanding-the-output-files)
10. [Interpreting Field Metadata](#10-interpreting-field-metadata)
11. [Interpreting the Reports](#11-interpreting-the-reports)
12. [Configuration Reference](#12-configuration-reference)
13. [What Cannot Be Migrated](#13-what-cannot-be-migrated)
14. [Safety and Audit Trail](#14-safety-and-audit-trail)
15. [Troubleshooting](#15-troubleshooting)

---

## 1. What the Tool Does

`tableau-migrate` reads Tableau workbooks (`.twb` / `.twbx`) and data sources (`.tds` / `.tdsx`) and converts them to **LookML** — the modelling language used by Looker.

The pipeline has five stages:

| Stage | What happens |
|---|---|
| **ingest** | XML is parsed; fields, joins, and metadata are extracted |
| **analyze** | An LLM enriches each field with a LookML type, SQL expression, confidence score, and reasoning |
| **decide** | High-risk fields are classified; unsupported features are flagged |
| **generate** | LookML files are written using the enriched model |
| **validate** | Deterministic checks (syntax, duplicates, secret leaks, audit coverage) run; failures trigger a refinement loop (up to 2 retries) |

The output is a folder of `.lkml` files plus a set of human-readable reports.

---

## 2. Prerequisites and Setup

### Python backend

```bash
pip install -e ".[dev]"
```

Requires **Python ≥ 3.12**.

### Environment variables

Copy `.env.example` to `.env` and set your key:

```bash
cp .env.example .env
# Edit .env:
OPENAI_API_KEY=sk-...        # if using OpenAI (default)
ANTHROPIC_API_KEY=...        # if using Anthropic
```

Only the key for your configured provider is needed. Keys are **never** written to any output file or log.

### Web UI (optional)

Requires **Node.js ≥ 20**.

```bash
# Terminal 1 — backend on port 8000
make serve

# Terminal 2 — frontend on port 3000
make ui-dev
```

Open `http://localhost:3000`.

---

## 3. Preparing Your Input Files

### Recommended: a folder with both file types

Put your workbook and data source in the same folder:

```
input/
  sales_report.twb      ← dashboards & worksheets
  sales_data.tds        ← field definitions & metadata
```

The tool matches them by datasource caption and merges field definitions automatically (`source_type: "combined"`). This produces the richest possible semantic layer.

### Single-file input

Passing only a `.twb` / `.twbx` works but field metadata may be incomplete.

### What happens with missing files

| Files present | `source_type` | Effect |
|---|---|---|
| `.twb` + `.tds` | `combined` | Full metadata |
| `.twb` only | `workbook` | Field metadata may be incomplete |
| `.tds` only | `datasource` | No worksheet or dashboard context |

---

## 4. Running a Migration — Web UI

### Step 1: Open the dashboard

Navigate to `http://localhost:3000`. The dashboard lists all previous migration runs with their status (`running`, `complete`, `failed`).

### Step 2: Start a new migration

Click **New Migration**. A dialog opens with two input modes:

- **Files** — pick a workbook file (`.twb` / `.twbx`) and, optionally, a data source file (`.tds` / `.tdsx`).
- **Folder** — select a folder; the UI automatically finds the first workbook and data source inside it.

Then choose a **Mode**:

| Mode | Behaviour |
|---|---|
| **Auto** | The pipeline runs end-to-end without stopping; all LLM decisions are made automatically |
| **Assisted** | The pipeline pauses on low-confidence fields and shows a decision card for each one |

Click **Start Migration**. The UI navigates to the live monitor page.

### Step 3: Monitor progress

See [Section 6](#6-monitoring-pipeline-progress).

### Step 4: Review results

When the pipeline finishes, click **View Results →** or **Review Fields →**.

---

## 5. Running a Migration — CLI

### Full migration (produces LookML)

```bash
# Folder input (recommended)
tableau-migrate migrate input/ --target lookml --output out/ --mode auto

# Single file
tableau-migrate migrate sales.twb --target lookml --output out/

# Assisted mode — pauses for human decisions
tableau-migrate migrate input/ --target lookml --output out/ --mode assisted

# Verbose logging
tableau-migrate migrate input/ --target lookml --output out/ --debug
```

### Analyze only (no LookML generated)

Useful for inspecting the semantic model before committing to a full migration:

```bash
tableau-migrate analyze input/ --output out/
```

This runs `ingest → analyze → decide` and writes all artifacts except `.lkml` files.

### Validate an existing output directory

```bash
tableau-migrate validate out/
```

Exits with code `0` on success, `5` on failure. Writes `out/reports/validation_report.md`.

### Start only the backend server

```bash
tableau-migrate serve --output-dir ./output --port 8000
tableau-migrate serve --output-dir ./output --config config.yaml  # with LLM defaults
tableau-migrate serve --output-dir ./output --open                 # auto-opens browser
```

### Exit codes

| Code | Meaning |
|---|---|
| `0` | Success |
| `2` | Paused for human decision (assisted mode) |
| `3` | Configuration error |
| `4` | Ingestion / parse error |
| `5` | Validation failure |

---

## 6. Monitoring Pipeline Progress

The monitor page (`/migrate/<id>`) shows a **pipeline progress bar** with five steps:

```
ingest ──── analyze ──── decide ──── generate ──── validate
  ✓             ✓           ⟳           ○              ○
```

| Icon | Meaning |
|---|---|
| ✓ (green) | Phase completed successfully |
| ⟳ (spinning blue) | Phase is currently running |
| ○ (grey) | Phase has not started yet |

Below the progress bar, a **Live Log** streams real-time messages from each phase. Each line shows which graph node is processing.

### Assisted mode — decision cards

In assisted mode the pipeline pauses when it encounters a field it cannot classify confidently. A **Pending Decisions** section appears above the log. For each paused field you will see:

- The field name and its Tableau formula
- A description of why it needs a decision
- Buttons to approve or reject the suggested translation

Once all pending decisions are submitted the pipeline resumes automatically.

### Completion banner

When the pipeline finishes, a green banner appears:

- **Migration complete!** with a **View Results →** link.
- If any fields need human review: **N fields need review** with a **Review Fields →** link.

---

## 7. Exploring the Results

The Explorer page (`/explore/<id>`) has six tabs:

### Fields tab

A sortable, filterable table of every field in the migration:

| Column | What it shows |
|---|---|
| **Name** | Normalized LookML name (snake_case) |
| **Original** | The original Tableau field name |
| **LookML Type** | `dimension`, `measure`, `dimension_group`, `filter`, `parameter`, or `unsupported` |
| **Datatype** | Underlying data type (`string`, `number`, `date`, etc.) |
| **Confidence** | Colour-coded dot + percentage (see [Section 10](#10-interpreting-field-metadata)) |
| **Risk** | `low`, `medium`, or `high` |
| **Review** | A red **Review** badge if the field needs human attention; a blue **✎ Edited** badge if an override has been saved |

**Filtering and sorting:**
- Use the type dropdown to filter by LookML type.
- Toggle **Needs Review Only** to show only flagged fields.
- Click any column header to sort; click again to reverse.

**Expanding a row:** Click a row to expand it and see the inline field editor, where you can change the LookML type and save the update directly to the semantic model JSON.

### Graph tab

An interactive force-directed graph showing the semantic relationships between views and fields. Nodes represent views; edges represent join relationships extracted from the Tableau join tree.

Click **Expand** (top-right) for a full-screen view.

### LookML tab

A file browser showing every generated `.lkml` file with syntax highlighting. Use this to verify the output before importing it into Looker.

### Debugging tab

Renders the markdown and CSV reports produced by the pipeline:

- `migration_report.md` — field counts, unsupported counts, warnings by stage
- `decision_log.md` — per-field decisions with confidence, reasoning, and source
- `unsupported_features.md` — features that could not be migrated
- `warnings.md` — non-fatal issues encountered during the run
- `field_mapping.csv` — machine-readable Tableau-name → LookML-name mapping

### Mapping tab

A side-by-side diff view showing the original Tableau formula or datatype next to the generated SQL expression for each field. Useful for spot-checking translation accuracy.

### Reasoning tab

A collapsible list of every LLM reasoning record. Each record shows:

- The field or phase it applies to
- A confidence indicator (coloured dot)
- The full reasoning chain (the LLM's step-by-step justification)
- Alternatives considered by the LLM
- Token usage (prompt tokens, completion tokens, total)

This tab is the primary tool for understanding *why* the LLM made a particular decision.

---

## 8. Reviewing and Correcting Fields

When the pipeline marks fields `needs_human_review`, you should visit the Review page (`/migrate/<id>/review`) before importing LookML into Looker.

### How to get there

- Click **Review Fields →** on the completion banner, or
- Click the amber **Review N fields** button in the Explorer header, or
- Click the red **Review** badge next to a field in the Fields tab.

### The Review workflow

The Review page has a **sidebar** listing all flagged fields sorted by confidence (lowest first) and a **main panel** showing:

1. **Field Context** — the original Tableau formula, the generated SQL expression, the inferred LookML type, confidence score, migration risk, and the LLM's reasoning.
2. **LookML Editor** — an editable text area pre-populated with the generated LookML block for that field.

**To correct a field:**

1. Read the Field Context — understand what the original formula does and what the LLM generated.
2. Edit the LookML block in the editor as needed.
3. Click **Accept** — the override is saved to `overrides.json` in the run directory. The field's status in the sidebar changes to ✓.
4. Click **Skip** to move to the next field without saving.
5. When you have accepted all the fields you want to correct, click **Apply Overrides** — this patches the `.lkml` files on disk with every saved override.

> **Important:** Clicking Accept only *stages* the override. The `.lkml` files are not modified until you click **Apply Overrides**. Overrides are idempotent — you can apply them multiple times safely.

### Warning about unapplied overrides

If you navigate away with accepted-but-not-applied overrides, the browser will warn you. Your overrides remain saved in `overrides.json` and can be applied later via the API or by revisiting the page.

---

## 9. Understanding the Output Files

A completed migration run produces this directory structure:

```
<output>/
  inventory.json                ← raw parsed Tableau inventory
  normalized_semantic_model.json  ← enriched field model (source of truth)
  semantic_graph.json           ← view/relationship graph
  reasoning_log.json            ← LLM reasoning records (when LLM was used)
  events.jsonl                  ← pipeline event stream (consumed by WebSocket)
  overrides.json                ← saved field overrides (created after Review)
  lookml/
    models/
      migrated.model.lkml       ← explore definitions + join blocks
    views/
      *.view.lkml               ← one file per table
  reports/
    migration_report.md         ← summary counts and warnings
    decision_log.md             ← per-field decisions with reasoning
    field_mapping.csv           ← Tableau name → LookML name mapping
    unsupported_features.md     ← features that could not be migrated
    warnings.md                 ← non-fatal issues
    validation_report.md        ← pass/fail result of all validation checks
  llm/
    llm_audit_log.json          ← one record per LLM call (when LLM was used)
  logs/
    run_<id>.jsonl              ← detailed structured log of the run
```

### Key files explained

**`normalized_semantic_model.json`**
The enriched semantic model — the canonical intermediate representation. Every field has `name`, `original_name`, `lookml_type`, `datatype`, `sql`, `confidence`, `migration_risk`, `needs_human_review`, and `reasoning`. This file is updated in-place when you save a field type change from the Fields tab.

**`semantic_graph.json`**
A graph of views and their join relationships extracted deterministically from the Tableau XML. Used to render the Graph tab.

**`lookml/models/migrated.model.lkml`**
The Looker model file. Contains `explore:` blocks with `join:` definitions for multi-table datasources. Import this and the view files into your Looker project.

**`lookml/views/*.view.lkml`**
One view file per physical table. Each file contains `dimension:`, `measure:`, `dimension_group:`, `filter:`, and `parameter:` blocks.

**`llm/llm_audit_log.json`**
Every LLM call is logged here with the model, decision, confidence, and a short reasoning summary. API keys and connection strings are **never** present in this file.

---

## 10. Interpreting Field Metadata

### Confidence score

The confidence score is the LLM's self-reported certainty that its translation is correct. It is clamped to `[0.0, 1.0]`.

| Score | Colour | Interpretation |
|---|---|---|
| ≥ 0.75 | Green | High confidence — translation is likely correct |
| 0.50 – 0.74 | Amber | Medium confidence — review recommended |
| < 0.50 | Red | Low confidence — human review required |

The default threshold is `0.75`. Fields below this threshold are automatically flagged `needs_human_review`.

### Migration risk

| Risk level | Meaning |
|---|---|
| **low** | Standard field type; straightforward SQL; no complex dependencies |
| **medium** | Uses a pattern with partial support (e.g. `INCLUDE`/`EXCLUDE` LOD, complex CASE) |
| **high** | Unsupported pattern detected, or confidence is low, or the field is a table calculation |

### `needs_human_review` flag

Set to `true` when any of the following are true:

- Confidence is below the configured threshold (default 0.75)
- Migration risk is `high`
- The LLM validator rejected the generated SQL
- The field uses an `INCLUDE` or `EXCLUDE` LOD expression
- The generated LookML type is `unsupported`

### LookML types

| Type | Tableau equivalent |
|---|---|
| `dimension` | Non-aggregate calculated field or plain column |
| `measure` | Aggregate expression (`SUM`, `AVG`, `COUNT`, etc.) |
| `dimension_group` | Date or datetime field (generates `timeframes`) |
| `filter` | Boolean or filter-only field |
| `parameter` | Tableau parameter |
| `unsupported` | Field cannot be represented in LookML; documented only |

---

## 11. Interpreting the Reports

### `migration_report.md`

High-level summary produced after every run:

- **Total fields processed** — number of fields in the normalized model
- **Unsupported fields** — count of fields with `lookml_type: unsupported`
- **Dashboards generated** — count of `.dashboard.lkml` files (if any)
- **Warnings by Stage** — non-fatal issues grouped by pipeline phase (ingest, analyze, generate, etc.)

### `decision_log.md`

One entry per field where a classification decision was recorded. Each entry shows:

- `decision` — the chosen LookML type or `needs_human_review`
- `confidence` — score at decision time
- `reason` — human-readable justification from the LLM
- `assumptions` — any assumptions made during translation
- `source` — `llm` (LLM-assisted) or `deterministic` (rule-based)
- `provider` / `model` — the LLM used (only for LLM-assisted decisions)

### `unsupported_features.md`

Fields or constructs that could not be migrated:

- `feature_type` — what kind of unsupported feature it is (e.g. `table_calculation`, `nested_lod`)
- `source_object` — the original Tableau field name
- `reason` — why it cannot be migrated
- `recommended_next_action` — what to do next (e.g. "Implement manually in LookML using `sql_table_name`")

### `field_mapping.csv`

Machine-readable mapping with columns: `tableau_name`, `normalized_name`, `target_lookml_object`, `classification`, `confidence`, `status` (`mapped` or `unsupported`). Useful for reconciliation spreadsheets.

### `validation_report.md`

Result of all post-generation checks:

| Check | What it verifies |
|---|---|
| Required artifacts | All expected output files exist |
| Graph completeness | Every datasource in the model appears in the graph |
| LookML syntax | No unbalanced braces in `.lkml` files |
| No unsupported in LookML | `unsupported` fields were not emitted as LookML blocks |
| No duplicate identifiers | No field name appears twice in the same view |
| Decision coverage | Every high-risk field has a decision-log entry |
| LLM audit coverage | Every LLM-assisted decision has an audit record |
| No secrets in reports | No API keys, passwords, or connection strings in report files |

A `passed: true` result means all checks passed. If the run failed validation and the refinement loop was exhausted, review the specific failures listed in this file.

---

## 12. Configuration Reference

Create a `config.yaml` file (copy from the repo root `config.yaml`) to customise the pipeline:

```yaml
mode: auto                    # auto | assisted
confidence_threshold: 0.75    # 0.0–1.0; fields below this are flagged for review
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
  provider: openai            # openai | anthropic
  model: gpt-4.1              # omit to use the provider default
  temperature: 0
  max_retries: 3
  timeout_seconds: 60
```

All keys are optional — defaults are applied for any missing values.

### Switching to Anthropic

```yaml
llm:
  provider: anthropic
  # model defaults to claude-sonnet-4-20250514 when omitted
```

Set `ANTHROPIC_API_KEY` in your environment.

### Using a config file with the server

```bash
tableau-migrate serve --output-dir ./output --config config.yaml
```

The server-level config applies as defaults for all runs. Per-request config (sent in the `POST /api/migrations` body) takes precedence.

### Key options explained

**`confidence_threshold`** — Any field with a confidence score below this value is automatically flagged `needs_human_review`. Lower values accept more uncertain translations automatically; higher values flag more fields for review.

**`mode: assisted`** — The pipeline pauses before processing ambiguous fields, showing a decision card in the UI. Resume by submitting decisions.

**`naming.preserve_labels`** — When `true`, LookML `label:` properties are populated with the original Tableau display name.

**`defaults.divide_by_zero_behavior: nullif`** — Ratio expressions (`SUM(a) / SUM(b)`) are wrapped in `NULLIF(SUM(b), 0)` to avoid division-by-zero errors. Set to `none` to disable this.

---

## 13. What Cannot Be Migrated

The following Tableau constructs produce entries in `unsupported_features.md` but **no LookML output**:

| Construct | Reason |
|---|---|
| Table calculations (`WINDOW_SUM`, `RUNNING_TOTAL`, `RANK`, `INDEX`, etc.) | Operate over result-set partitions; LookML has no equivalent |
| Nested LOD expressions | Too ambiguous for automated translation |
| Set actions and set-based filters | No LookML equivalent |
| Cross-datasource joins | Would require manual view stitching |
| Custom SQL data sources | Require manual review of raw SQL |
| `dbt` migration target | Not implemented |

### Partially supported: LOD expressions

| Variant | What happens |
|---|---|
| `{FIXED ...}` | LLM generates a derived table view + explore join |
| `{INCLUDE ...}` | LLM makes a best-effort translation; `needs_human_review` flag remains set |
| `{EXCLUDE ...}` | LLM makes a best-effort translation; `needs_human_review` flag remains set |
| Nested LOD | Always `unsupported`; no LookML emitted |

Always verify FIXED LOD output in the Reasoning tab and Review page before deploying to Looker.

---

## 14. Safety and Audit Trail

### What is never sent to the LLM

The following are stripped before any LLM call:

- Connection strings, server/host names
- Passwords, API keys, tokens, secrets
- Usernames, emails, database names

Only `name`, `formula`, `datatype`, `role`, and `label` are forwarded.

### Audit log

Every LLM call is recorded in `llm/llm_audit_log.json`:

| Field | Description |
|---|---|
| `provider` | LLM provider (`openai` or `anthropic`) |
| `model` | Model name |
| `decision` | The classification decision or `needs_human_review` |
| `confidence` | Score at decision time |
| `reason` | LLM's justification |
| `human_review_recommended` | `true` if confidence was low or output was unparseable |
| `warning` | Set if retries were exhausted |

### LLM output is always a suggestion

All LLM-generated SQL is passed through a deterministic validator before being accepted. If validation fails, the field is marked `needs_human_review` and no generated SQL appears in the output. The audit log records what happened and why.

---

## 15. Troubleshooting

### Run shows `failed` status

1. Check `events.jsonl` for the last error event.
2. Check `logs/run_<id>.jsonl` for the detailed structured log.
3. Common causes:
   - Missing or expired API key — verify your `.env` file.
   - The input file is malformed XML — try opening it in Tableau Desktop first.
   - A network timeout to the LLM API — increase `llm.timeout_seconds` in `config.yaml`.

### Validation fails after generation

Open `reports/validation_report.md` to see which checks failed. Common failures:

- **Unbalanced braces** — the LLM generated malformed LookML. The refinement loop retries automatically (up to 2 times). If it still fails, review the specific field in the Review page.
- **No secrets in reports** — a sensitive value leaked into a report. Check the raw Tableau file for plaintext credentials in field names or formulas.
- **Decision coverage** — a high-risk field has no decision-log entry. This usually means the `decide` phase was interrupted.

### Too many fields flagged for review

Lower the `confidence_threshold` in `config.yaml` (e.g. from `0.75` to `0.60`). Fields between the new and old threshold will be auto-translated instead of flagged.

### LookML type is `unsupported` for a field I expect to work

Check the formula in the Fields tab or `decision_log.md`. The field may use a table calculation or nested LOD — see [Section 13](#13-what-cannot-be-migrated). If the formula is a standard expression, open a Reasoning record for that field and check whether the LLM misclassified it, then use the Review page to correct it manually.

### The Graph tab is empty

The semantic graph requires at least one datasource with fields. If the input was a `.tds` file only (no workbook), the graph will be sparse but still valid. If it is completely empty, the `ingest` phase may have failed silently — check `events.jsonl`.

### The UI cannot connect to the backend

Confirm the backend is running:

```bash
make serve
```

The UI expects the backend at `http://localhost:8000`. If you changed the port, update the Next.js proxy config or pass `--port` to `serve`.
