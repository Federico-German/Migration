## Context

`extract_inventory()` in `src/tableau_migrate/inventory/extractor.py` reads the workbook name from `root.get("source-build")`, which is the Tableau application version string (e.g. `"2023.1.0"`). The `TableauDocument` already carries `source_path: str` — set by the parser from the original file path — but the extractor ignores it. The `<workbook>` XML element in real Tableau files never has a `name` attribute; identity lives in the filename.

## Goals / Non-Goals

**Goals:**

- Derive workbook name from the `.twb` filename (stem of `doc.source_path`).
- Honor `root.get("caption")` as a higher-priority human-readable name when present.
- Add regression tests that pin the correct behavior.

**Non-Goals:**

- Changing the `TableauDocument` dataclass or the loader pipeline.
- Propagating the original `.twbx` outer path into `source_path` (separate concern).
- Modifying normalization logic — it already handles any string correctly.

## Decisions

### D1: Name derivation priority — caption → filename stem

**Decision:** Use `root.get("caption")` if present, otherwise `Path(doc.source_path).stem`.

**Rationale:** Tableau Desktop allows users to set a caption on the workbook element; when present, it's the best human-readable name. Otherwise the filename is the canonical identity. The `source-build` attribute is never an identity field.

**Alternatives considered:**
- *Always use filename*: Simpler but ignores explicit user-set captions.
- *Add a dedicated `name` attribute to `TableauDocument`*: Over-engineering for a one-line fix.

### D2: Fix site is `extract_inventory`, not `normalize_inventory`

**Decision:** Fix at the extraction layer where the wrong attribute is read, not downstream in normalization.

**Rationale:** Root-cause fix. Normalization already handles arbitrary string input correctly — the bug is purely in extraction.

## Risks / Trade-offs

- **`.twbx` temp path concern** → `source_path` for `.twbx` files points to the inner `.twb` extracted into a temp dir. The inner `.twb` filename is the original workbook name (e.g. `Superstore.twb`), so `Path(...).stem` still produces the correct result. No mitigation needed.
- **Existing test assertions** → Tests that call `extract_inventory` on fixtures and check the downstream normalized workbook name/id will now get different values. These must be identified and updated. Risk is low: investigation shows no existing test directly asserts `workbook_name` from `extract_inventory`.
