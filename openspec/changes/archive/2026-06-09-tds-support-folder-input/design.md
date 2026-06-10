## Context

The pipeline currently accepts a single `.twb`/`.twbx` file path (`input_path` in agent state). The loader validates the extension, extracts/parses XML, and returns a `TableauDocument`. The extractor then traverses the `<workbook>` root to pull out datasources, worksheets, and dashboards into a `WorkbookInventory`. Everything downstream — normalization, graph building, LookML generation — consumes this workbook-centric model.

TDS files have a different XML structure: the root element is `<datasource>` (not `<workbook>`). The content inside a `<datasource>` element is structurally identical to what appears inside `<datasources>` in a workbook — connections, columns, calculations, drill-paths. This means the existing `_extract_datasources()` logic is almost entirely reusable.

## Goals / Non-Goals

**Goals:**
- Accept an input folder and discover `.twb`/`.twbx` + `.tds`/`.tdsx` files
- Parse TDS files into `TableauDocument` (reuse existing XML parser)
- Extract `DatasourceInventory` from standalone `<datasource>` root
- Merge TDS datasources into workbook inventory by caption matching
- Rename `NormalizedWorkbook` → `NormalizedSemanticLayer` with source type
- Warn (not error) when either file type is missing

**Non-Goals:**
- Multiple workbooks or multiple TDS files per folder
- Merge strategies beyond caption matching
- UI or API changes

## Decisions

### Decision 1: Folder-based discovery replaces single file path

**Choice:** New `scan_input_folder(path) → ScanResult` function in a new `ingestion/discovery.py` module. Returns discovered TWB and TDS paths plus warnings.

```
scan_input_folder(folder_path):
    twb_files = glob *.twb, *.twbx
    tds_files = glob *.tds, *.tdsx

    if not twb_files and not tds_files:
        raise NoTableauFilesError(folder_path)

    warnings = []
    if not twb_files:
        warnings.append("No workbook (.twb/.twbx) found — proceeding datasource-only")
    if not tds_files:
        warnings.append("No data source (.tds/.tdsx) found — proceeding workbook-only")

    return ScanResult(
        twb_path=twb_files[0] if twb_files else None,
        tds_path=tds_files[0] if tds_files else None,
        warnings=warnings,
    )
```

**Alternatives considered:**
- (A) Accept multiple file paths as arguments — rejected: more complex API, folder is simpler
- (B) Detect file vs folder in `load_workbook()` — rejected: mixes concerns, loader should parse one file

**Rationale:** A separate discovery module keeps concerns clean. The loader stays file-focused. Discovery is independently testable. The `ScanResult` dataclass makes the output explicit.

### Decision 2: TDS loading in existing `loader.py`

**Choice:** New `load_datasource(path) → TableauDocument` function alongside existing `load_workbook()`. Mirrors the same pattern: validate extension (`.tds`/`.tdsx`), extract zip if `.tdsx`, delegate to `parse_file()`.

```python
_DATASOURCE_EXTENSIONS = {".tds", ".tdsx"}

def load_datasource(path: Path | str) -> TableauDocument:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in _DATASOURCE_EXTENSIONS:
        raise UnsupportedFileTypeError(suffix)
    if suffix == ".tds":
        return parse_file(path)
    with _extracted_tds(path) as tds_path:
        return parse_file(tds_path)
```

**Rationale:** The XML parser is already format-agnostic. The only difference is the zip extraction (`.tdsx` contains `.tds` instead of `.twb`). Keeping it in `loader.py` alongside `load_workbook()` is natural.

### Decision 3: TDS extraction reuses `_extract_datasources()` internals

**Choice:** New public function `extract_datasource_file(doc: TableauDocument) → DatasourceInventory` in `extractor.py`. It wraps the TDS root element in a synthetic `<datasources>` parent and delegates to `_extract_datasources()`.

```python
def extract_datasource_file(doc: TableauDocument) -> DatasourceInventory:
    root = doc.root
    if root.tag != "datasource":
        raise TableauParseError(
            f"Expected <datasource> root, got <{root.tag}>"
        )
    # Wrap in synthetic <datasources> container to reuse existing logic
    container = Element("datasources")
    container.append(root)
    warnings: list[str] = []
    datasources = _extract_datasources(container, warnings)
    if not datasources:
        raise TableauParseError("No datasource extracted from TDS file")
    return datasources[0]
```

**Alternatives considered:**
- (A) Write a separate `_extract_single_datasource()` — rejected: duplicates 80% of `_extract_datasources()` loop body
- (B) Refactor `_extract_datasources()` to accept a single element — rejected: changes existing function signature, higher risk

**Rationale:** The synthetic wrapper is a one-liner that lets us reuse all existing extraction logic unchanged. No risk to existing workbook extraction.

### Decision 4: Caption-based merge in new `inventory/merge.py`

**Choice:** `merge_tds_into_workbook(wb: WorkbookInventory, tds_datasources: list[DatasourceInventory]) → WorkbookInventory`. Matches by `caption` field.

```
merge_tds_into_workbook(wb, tds_list):
    tds_by_caption = {ds.caption: ds for ds in tds_list if ds.caption}
    merged_datasources = []
    warnings = list(wb.warnings)

    for wb_ds in wb.datasources:
        match_key = wb_ds.caption
        if match_key and match_key in tds_by_caption:
            tds_ds = tds_by_caption[match_key]
            # Replace stub with TDS version, preserving workbook name
            merged = tds_ds.model_copy(update={"name": wb_ds.name})
            merged_datasources.append(merged)
        else:
            merged_datasources.append(wb_ds)
            if match_key:
                warnings.append(
                    f"Workbook datasource {wb_ds.caption!r} has no matching TDS"
                )

    return wb.model_copy(update={
        "datasources": merged_datasources,
        "warnings": warnings,
    })
```

**Rationale:** Caption matching is the most human-visible and stable identifier. The `name` attribute in the workbook XML is often a generated internal ID (e.g., `federated.0k1j2n3`), while `caption` is what the user sees. Preserving the workbook's `name` after merge ensures worksheet references (which use the internal name) continue to work.

### Decision 5: `NormalizedSemanticLayer` replaces `NormalizedWorkbook`

**Choice:** Rename `NormalizedWorkbook` to `NormalizedSemanticLayer` in `semantic/models.py`. Add `source_type: Literal["workbook", "datasource", "combined"]` field.

```python
class NormalizedSemanticLayer(BaseModel):
    id: str
    name: str
    label: str
    source_type: Literal["workbook", "datasource", "combined"] = "workbook"
    dashboards: List[NormalizedDashboard] = Field(default_factory=list)
    worksheets: List[NormalizedWorksheet] = Field(default_factory=list)
    datasources: List[NormalizedDatasource] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)

    model_config = {"frozen": True}
```

**Rationale:** Structurally identical to `NormalizedWorkbook` plus one discriminator field. All downstream consumers already access `.datasources`, `.worksheets`, `.dashboards` — the rename is mechanical. `source_type` lets downstream code (graph builder, LookML writer, reports) know the provenance and skip worksheet/dashboard logic when `source_type == "datasource"`.

### Decision 6: Updated ingest phase flow

**Data flow:**

```
┌──────────────────────────────────────────────────────────────────────┐
│ run_ingest_phase(state)                                              │
│                                                                      │
│   input_path = state["input_path"]                                   │
│                                                                      │
│   if is_directory(input_path):                                       │
│     scan = scan_input_folder(input_path)                             │
│     ┌──────────────────────────────────────────────────────────────┐ │
│     │ TWB found?  → load_workbook() → extract_inventory()         │ │
│     │ TDS found?  → load_datasource() → extract_datasource_file()│ │
│     │ Both found? → merge_tds_into_workbook(wb, [tds])           │ │
│     │ source_type = "combined" | "workbook" | "datasource"        │ │
│     └──────────────────────────────────────────────────────────────┘ │
│   else:                                                              │
│     # Backward compat: single file path (existing behavior)          │
│     load_workbook(input_path) → extract_inventory()                  │
│     source_type = "workbook"                                         │
│                                                                      │
│   normalize() → NormalizedSemanticLayer(source_type=...)             │
│   build_graph()                                                      │
│                                                                      │
│   return { raw_inventory, normalized_model, semantic_graph_json }    │
└──────────────────────────────────────────────────────────────────────┘
```

**Backward compatibility:** If `input_path` is a file (not a directory), the existing single-file behavior is preserved. This means zero breaking changes for current CLI/API callers.

### Decision 7: TDS-only produces a datasource-only inventory

When no workbook is found, the pipeline creates a minimal `WorkbookInventory` from the TDS:

```python
WorkbookInventory(
    workbook_name=Path(tds_path).stem,
    datasources=[tds_datasource],
    worksheets=[],
    dashboards=[],
    warnings=scan.warnings,
)
```

Normalization then produces a `NormalizedSemanticLayer` with `source_type="datasource"`, empty worksheets/dashboards. The graph builder skips worksheet and dashboard nodes. The LookML writer still generates views (datasources are present). Reports note the lack of usage context.

## Risks / Trade-offs

**Caption mismatch** → If the workbook caption differs from the TDS caption (e.g., user renamed it in the workbook), the merge silently falls back to the thin stub. Mitigation: Warning emitted for unmatched datasources. Future improvement: fuzzy matching or secondary match by connection details.

**Multiple TDS files** → POC takes the first `.tds`/`.tdsx` found. If the folder contains multiple data source files, some are silently ignored. Mitigation: Warning lists all found files, notes only the first is used.

**XML root detection** → The `extract_datasource_file()` function checks `root.tag == "datasource"`. If a `.tds` file has an unexpected root tag (e.g., wrapped in metadata), it fails with a clear `TableauParseError`. Mitigation: Tableau Desktop always writes `<datasource>` as root for `.tds` files.

**Rename churn** → `NormalizedWorkbook → NormalizedSemanticLayer` touches every consumer. Mitigation: Mechanical rename, all caught by type checker. A `NormalizedWorkbook = NormalizedSemanticLayer` alias could ease migration but adds confusion — prefer clean rename.

**Backward compat for `input_path`** → Existing callers pass a file path. The ingest phase detects file vs directory and branches. Mitigation: `Path.is_dir()` check at the top of the phase, no ambiguity.
