# Audit and Safety

This document describes the redaction policy, audit-record schema,
validation gates, and the principle that LLM output is always a
suggestion—never a final decision.

---

## Redaction Policy

Before any data is sent to OpenAI, the following fields are stripped
from the field-info dict passed to `classify_field`:

| Sensitive field names (case-insensitive) |
|---|
| `server`, `host`, `hostname` |
| `password` |
| `api_key`, `token`, `secret` |
| `connection_string` |
| `user`, `username`, `email` |
| `dbname` |

Additionally, only an explicit allowlist of field-info keys is forwarded
to the LLM prompt. Any key not on the allowlist is dropped silently.

### Allowlist for `classify_field` calls

```
name, formula, datatype, role, label
```

### How the API key is protected

- `OPENAI_API_KEY` is read once at provider construction time.
- It is stored as a private instance variable (`self._api_key`).
- It is **never** included in any prompt, log, audit record, or report.
- Unit tests verify this property explicitly.

---

## Audit Record Schema

Every LLM call appends one `LLMAuditRecord` to the in-memory audit list.
When any LLM calls were made during a run, the list is serialized to
`<output>/llm/llm_audit_log.json`.

| Field | Type | Description |
|---|---|---|
| `provider` | `str` | Always `"openai"` in this POC |
| `model` | `str` | Model name (e.g. `"gpt-4o-mini"`) |
| `input_summary` | `str` | Short description of the input (no raw data) |
| `output_summary` | `str` | Truncated raw LLM output (first 200 chars) |
| `decision` | `str` | Classification decision or `"needs_human_review"` |
| `confidence` | `float` | Clamped to `[0.0, 1.0]` |
| `reason` | `str` | Human-readable justification |
| `human_review_recommended` | `bool` | `True` when confidence is low or output was unparseable |
| `warning` | `str \| None` | Set when retries were exhausted or output was unparseable |

Audit records **never** contain the API key, passwords, or full
connection strings. The validation framework checks this on every run.

---

## Validation Gates

The validation runner (`validation/runner.py`) runs the following checks
after every migration:

| Check | Failure condition |
|---|---|
| Required artifacts | Any file from the required list is missing |
| Graph completeness | A datasource in the normalized model is absent from the semantic graph |
| LookML syntax | A `.lkml` file has unbalanced braces |
| No unsupported in LookML | An unsupported field name appears as a LookML block |
| No duplicate identifiers | The same identifier appears twice in one view file |
| Decision coverage | A high-risk item has no matching decision-log entry |
| LLM audit coverage | An LLM-assisted decision has no matching audit record |
| No secrets in reports | A sensitive pattern is detected in any report file |

Validation failures set `passed = False` on the `ValidationReport` and
cause `tableau-migrate validate` to exit with code `5`.

---

## LLM Output Is Always a Suggestion

The tool treats every LLM response as an **unverified suggestion**:

1. LLM-suggested SQL is passed through the deterministic SQL validator
   (`_validate_sql`) before being accepted.
2. If the validator rejects the SQL (e.g. it contains `<<<`, `>>>`, or
   other suspicious patterns), the field is marked `needs_human_review`
   and recorded in the audit log.
3. The final LookML file never contains LLM-suggested SQL that has not
   passed the validator.
4. Every LLM-assisted decision is recorded in `decision_log.md` with
   `provider: openai` and `model` so it is traceable.

This principle ensures that even if the LLM produces incorrect or
hallucinated output, the deterministic validator acts as a safety gate
and the audit trail makes every AI-assisted decision reviewable.
