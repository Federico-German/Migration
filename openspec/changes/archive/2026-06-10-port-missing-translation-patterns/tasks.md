## 1. Wrapped Null Safety — ZN(AGG([field]))

- [x] 1.1 RED: Write tests for `ZN(SUM([Sales]))`, `ZN(AVG([Profit]))`, `ZN(COUNTD([Customer ID]))` → `COALESCE(AGG(field), 0)` in `tests/unit/test_extended_translation.py`
- [x] 1.2 GREEN: Add `_ZN_AGG_RE` regex and handler in `src/tableau_migrate/calculations/translator.py` — insert after row-level arithmetic, before LLM fallback
- [x] 1.3 REFACTOR: Extract `_agg_to_sql()` helper (shared with simple-agg task) if duplication emerges

## 2. Null-Handling Functions — ZN, ISNULL, IFNULL

- [x] 2.1 RED: Write tests for `ZN([Discount])` → `COALESCE(discount, 0)`, `ISNULL([Ship Date])` → `ship_date IS NULL`, `IFNULL([Preferred Name], "Unknown")` → `COALESCE(preferred_name, 'Unknown')`, `IFNULL([Discount], 0)`, `IFNULL([Preferred], [Legal])` in `tests/unit/test_extended_translation.py`
- [x] 2.2 GREEN: Add `_ZN_RE`, `_ISNULL_RE`, `_IFNULL_RE` regexes and handlers in `src/tableau_migrate/calculations/translator.py` — insert after ZN(AGG) handler. `IFNULL` uses `_translate_value()` for the replacement arg.

## 3. Simple Aggregations — SUM, AVG, MIN, MAX, COUNT, COUNTD

- [x] 3.1 RED: Write tests for `SUM([Sales])`, `AVG([Profit Margin])`, `COUNTD([Customer ID])` → `COUNT(DISTINCT customer_id)`, `MIN([Order Date])`, `MAX([Discount])`, `COUNT([Order ID])` in `tests/unit/test_extended_translation.py`
- [x] 3.2 GREEN: Add `_SIMPLE_AGG_RE` regex and handler in `src/tableau_migrate/calculations/translator.py` — insert after null-handling handlers. Use `COUNTD` → `COUNT(DISTINCT ...)` mapping.

## 4. String Functions — UPPER, LOWER, TRIM, LEN, REPLACE

- [x] 4.1 RED: Write tests for `UPPER([Customer Name])`, `LOWER([Category])`, `TRIM([Product Name])`, `LEN([Description])` → `LENGTH(description)`, `REPLACE([Status], "Pending", "In Progress")` → `REPLACE(status, 'Pending', 'In Progress')` in `tests/unit/test_extended_translation.py`
- [x] 4.2 GREEN: Add consolidated `_STRING_FUNC_RE` regex with `_STRING_FUNC_MAP = {"UPPER": "UPPER", "LOWER": "LOWER", "TRIM": "TRIM", "LEN": "LENGTH"}` and separate `_REPLACE_RE` regex in `src/tableau_migrate/calculations/translator.py`

## 5. Date Functions — TODAY, NOW, DATEPART

- [x] 5.1 RED: Write tests for `TODAY()` → `CURRENT_DATE()`, `NOW()` → `CURRENT_TIMESTAMP()`, `DATEPART('year', [Order Date])` → `EXTRACT(YEAR FROM order_date)`, `DATEPART('month', [Ship Date])` → `EXTRACT(MONTH FROM ship_date)`, `DATEPART('iso_week', [Date])` → `needs_human_review` in `tests/unit/test_extended_translation.py`
- [x] 5.2 GREEN: Add `_TODAY_RE`, `_NOW_RE`, `_DATEPART_RE` regexes with `_DATEPART_MAP` dict in `src/tableau_migrate/calculations/translator.py`

## 6. Regression & Documentation

- [x] 6.1 RED: Add regression tests in `tests/unit/test_extended_translation.py` confirming all pre-existing patterns (aggregate ratio, IF/THEN/ELSE, IIF, CASE/WHEN, string concat, row arithmetic) still produce the same output
- [x] 6.2 GREEN: Run full test suite (`pytest tests/unit/ -x`) to confirm zero regressions
- [x] 6.3 Update `docs/SUPPORTED_CALCULATIONS.md` with new pattern sections for all five groups
