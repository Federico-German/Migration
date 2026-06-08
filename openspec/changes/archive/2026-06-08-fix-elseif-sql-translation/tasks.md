## 1. Deterministic IF/ELSEIF translator rule

- [x] 1.1 **RED** — Write tests for multi-branch `IF/ELSEIF/ELSE/END` translation in `tests/unit/test_calculation_translation.py`: two-branch ELSEIF, three-branch ELSEIF, ELSEIF without ELSE, ELSEIF with parameter refs, and verify `sql_candidate` never contains `ELSEIF`
- [x] 1.2 **GREEN** — Add `_IF_ELSEIF_RE` gate regex and `_translate_if_elseif` handler in `src/tableau_migrate/calculations/translator.py`; place the handler **before** the existing `_IF_THEN_ELSE_RE` check in `translate_formula()`
- [x] 1.3 **REFACTOR** — Verify simple IF/THEN/ELSE regression test still passes; clean up any duplication between the new handler and the existing IF/THEN/ELSE handler

## 2. Validator safety net — Tableau keywords in SQL blocks

- [x] 2.1 **RED** — Write tests for `validate_lookml_syntax` in `tests/unit/test_agent_tools.py`: ELSEIF in sql block → error; valid CASE WHEN → passes; ELSEIF in description only → passes
- [x] 2.2 **GREEN** — Add Tableau-keyword detection in `sql:` expressions within `validate_lookml_syntax` in `src/tableau_migrate/agent/tools.py`
- [x] 2.3 **REFACTOR** — Verify all existing validator tests pass; no false positives from the keyword check

## 3. Spec update and regression verification

- [x] 3.1 Update `openspec/specs/calculation-translation/spec.md` with the new multi-branch IF/ELSEIF scenarios
- [x] 3.2 Update `openspec/specs/validation-framework/spec.md` with the Tableau-keyword-in-SQL check scenarios
- [x] 3.3 Run the full test suite (`make test` or `pytest tests/`) and verify zero regressions
