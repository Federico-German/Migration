## 1. RED — Regression Tests

- [x] 1.1 Add test: workbook name derived from filename when no caption (parse XML with `source_path="complex_superstore.twb"`, assert `workbook_name == "complex_superstore"`)
- [x] 1.2 Add test: workbook name derived from caption attribute when present (`<workbook caption="My Custom Name" ...>`, assert `workbook_name == "My Custom Name"`)
- [x] 1.3 Add test: workbook name never uses source-build (`source-build="2023.1.0"`, file `sales_report.twb`, assert `workbook_name == "sales_report"`)

## 2. GREEN — Fix Implementation

- [x] 2.1 Change `extract_inventory()` in `src/tableau_migrate/inventory/extractor.py` line 37: replace `root.get("source-build")` with `root.get("caption") or Path(doc.source_path).stem`, add `from pathlib import Path` import
- [x] 2.2 Run new tests — all three must pass

## 3. REFACTOR — Existing Test Alignment

- [x] 3.1 Audit existing tests that call `extract_inventory` on fixture files and verify no assertions break due to changed workbook name values
- [x] 3.2 Run full test suite, fix any failures caused by the new workbook name derivation
