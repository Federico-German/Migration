## 1. Relocate Reference File and Add Dashboard Knowledge

- [x] 1.1 Move `lookml-reference.txt` from repo root to `src/tableau_migrate/knowledge/lookml/lookml-reference.txt`
- [x] 1.2 Extract §22 (LookML Dashboard Syntax, lines 1464-1700) into `src/tableau_migrate/knowledge/lookml/syntax/dashboards.md`
- [x] 1.3 Write test: `search_lookml_docs("dashboard filter listen")` returns content containing `listen` block documentation (`tests/unit/test_knowledge_search.py`)

## 2. Prompt Injection — Tests

- [x] 2.1 Write test: `_LOOKML_REFERENCE` is a non-empty string when `lookml-reference.txt` exists (`tests/unit/test_prompts.py`)
- [x] 2.2 Write test: `get_system_prompt("generate")` contains `## LookML Complete Reference` and reference content (`tests/unit/test_prompts.py`)
- [x] 2.3 Write test: `get_system_prompt("generate_dashboard")` contains `## LookML Complete Reference` and reference content (`tests/unit/test_prompts.py`)
- [x] 2.4 Write test: `get_system_prompt("analyze")` and `get_system_prompt("validate")` do NOT contain `## LookML Complete Reference` (`tests/unit/test_prompts.py`)

## 3. Prompt Injection — Implementation

- [x] 3.1 In `src/tableau_migrate/agent/prompts.py`: load `lookml-reference.txt` from `knowledge/lookml/` at module level into `_LOOKML_REFERENCE`, with try/except fallback to empty string + warning log
- [x] 3.2 Append `\n\n## LookML Complete Reference\n\n` + `_LOOKML_REFERENCE` to `GENERATE_SYSTEM_PROMPT` and `DASHBOARD_ENRICH_SYSTEM_PROMPT` (only when `_LOOKML_REFERENCE` is non-empty)
- [x] 3.3 Verify all tests pass: `pytest tests/unit/test_prompts.py tests/unit/test_knowledge_search.py -x`

## 4. Regression Check

- [x] 4.1 Run full unit test suite (`pytest tests/unit/ -x`) to confirm no regressions from the file relocation or prompt changes
