# tableau-migrate

A POC tool for migrating Tableau workbooks (`.twb` / `.twbx`) to LookML.

## Installation

```bash
pip install -e ".[dev]"
```

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `OPENAI_API_KEY` | Only for LLM-assisted features | OpenAI API key. Never logged or emitted to any output file. |

## CLI Usage

### analyze — ingest and analyze phases only, no LookML generated

```bash
tableau-migrate analyze <input.twb> --output <dir>
```

Runs the LangGraph agent graph through the ingest and analyze phases, then writes:
- `<dir>/inventory.json`
- `<dir>/normalized_semantic_model.json`
- `<dir>/semantic_graph.json`
- `<dir>/reports/` (report stubs)

### migrate — full pipeline

**Auto mode** (no human input required):
```bash
tableau-migrate migrate <input.twb> --target lookml --mode auto --output <dir>
```

**Assisted mode** (pauses for human decisions on low-confidence fields):
```bash
tableau-migrate migrate <input.twb> --target lookml --mode assisted --output <dir>
```

If paused (exit code 2), pending decision requests are written under `<dir>/decisions/pending/`.
Resume by supplying responses and re-running; the LangGraph checkpoint restores execution state.

Optional config file override:
```bash
tableau-migrate migrate <input.twb> --target lookml --output <dir> --config config.yaml
```

### validate — validate a migration output directory

```bash
tableau-migrate validate <dir>
```

Writes `<dir>/reports/validation_report.md`.

## Exit Codes

| Code | Meaning |
|---|---|
| 0 | Success |
| 2 | Paused for decision (assisted mode) |
| 3 | Configuration error (e.g. unsupported `--target`) |
| 4 | Ingestion / parse error |
| 5 | Validation failure |

## Output Artifacts

A successful `migrate` run produces:

```
<output>/
  inventory.json
  normalized_semantic_model.json
  semantic_graph.json
  lookml/
    models/migrated.model.lkml
    views/*.view.lkml
  reports/
    migration_report.md
    decision_log.md
    field_mapping.csv
    unsupported_features.md
    warnings.md
    validation_report.md
  llm/
    llm_audit_log.json        (only when LLM calls were made)
```

## Web UI

tableau-migrate includes a web UI for uploading workbooks, monitoring live
migration progress, and exploring results interactively.

### Start the full stack

Run in two terminals:

```bash
# Terminal 1 — FastAPI backend (port 8000)
tableau-migrate serve --output-dir ./output
# or: make serve

# Terminal 2 — Next.js UI (port 3000, proxies /api and /ws to :8000)
make ui-dev
```

Then open `http://localhost:3000` in your browser.

Use `--port` and `--open` on the serve command:

```bash
tableau-migrate serve --output-dir ./output --port 9000 --open
```

### Build the frontend

```bash
make ui-build   # outputs to ui/.next/
```

## Out-of-scope Features

The following Tableau constructs are **not migrated to LookML** in this POC
and will be documented in `reports/unsupported_features.md`:

- Table calculations (`WINDOW_SUM`, `RUNNING_TOTAL`, `RANK`, `INDEX`, etc.)
- LOD expressions (`{FIXED ...}`, `{INCLUDE ...}`, `{EXCLUDE ...}`)
- Parameters and parameter-driven actions
- Set actions and set-based filters
- Custom SQL data sources requiring manual review
- Cross-datasource joins
- `dbt` as a migration target (not supported in this POC)

## Sample Config (`config.yaml`)

```yaml
mode: auto
confidence_threshold: 0.75
```
