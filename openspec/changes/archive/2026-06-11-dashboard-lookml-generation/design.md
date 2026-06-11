## Context

The migration pipeline already carries dashboard and worksheet metadata end-to-end:

- **Extraction** (`inventory/extractor.py`): `_extract_dashboards()` parses `<dashboard>` elements, resolves `<zone>` elements to `WorksheetInventory` refs. `_extract_worksheets()` parses `<worksheet>` elements with field usage per datasource.
- **Inventory models** (`inventory/models.py`): `DashboardInventory` (name + worksheets), `WorksheetInventory` (name + fields_by_datasource + analytics_features).
- **Semantic models** (`semantic/models.py`): `NormalizedDashboard` (name + worksheet_names), `NormalizedWorksheet` (name + datasource_name + used_field_names).
- **Normalizer** (`semantic/normalize.py`): `_normalize_dashboards()` and `_normalize_worksheets()` produce normalized models.

What's missing is (a) mark type extraction from worksheets, and (b) a dashboard renderer + writer integration.

The LookML generation layer currently produces:
- `views/<name>.view.lkml` — via `render_view()` in `lookml/renderer.py`
- `models/migrated.model.lkml` — via `_render_model()` in `lookml/writer.py`

No dashboard files are generated.

## Goals / Non-Goals

**Goals:**
- Extract Tableau mark type per worksheet during inventory extraction
- Carry mark type through normalization into `NormalizedWorksheet`
- Render `.dashboard.lkml` files with correct viz types, explore refs, and field lists
- Write dashboard files to `output/lookml/dashboards/`

**Non-Goals:**
- Filter/listener mapping (Tableau filter actions → Looker `listen:` blocks)
- Spatial layout (proportional grid from Tableau zone coordinates)
- LLM-assisted dashboard generation (fully deterministic)
- Datasource-only (`.tds`) dashboard generation (dashboards exist only in workbooks)

## Decisions

### Decision 1: Mark type extraction point

**Choice**: Read `<mark class="...">` in `_extract_worksheets()` using `ws_el.find('.//mark')`.

**Alternatives considered**:
- Extract at normalization time by re-parsing XML → violates separation (normalizer shouldn't access raw XML)
- Extract from `<style>` elements → more complex, less reliable; `<mark>` is the standard location

**Rationale**: The extractor already iterates worksheet elements. Adding one `find()` call per worksheet is minimal overhead and keeps XML access in the extraction layer.

### Decision 2: Mark type stored on WorksheetInventory, not DashboardInventory

**Choice**: Add `mark_type: Optional[str] = None` to `WorksheetInventory` and `NormalizedWorksheet`.

**Alternatives considered**:
- Store on `DashboardInventory` per-element → would require a new intermediate model; mark type is a property of the worksheet, not the dashboard

**Rationale**: A worksheet has exactly one mark type. The dashboard references worksheets. Keeping mark type on the worksheet is the natural ownership.

### Decision 3: New module `lookml/dashboard.py` for rendering

**Choice**: Create `lookml/dashboard.py` with `render_dashboard()` function, following the same pattern as `render_view()` in `lookml/renderer.py`.

**Alternatives considered**:
- Add to `renderer.py` → would mix view and dashboard concerns in an already 360-line file
- Add to `writer.py` → writer is for I/O, not rendering

**Rationale**: Follows existing separation: `renderer.py` renders views, `dashboard.py` renders dashboards, `writer.py` writes files.

### Decision 4: Field reference resolution via lookup at render time

**Choice**: Build a `{raw_bracket_name → normalized_name}` lookup from `NormalizedDatasource.fields` at dashboard render time. Use it to convert worksheet `used_field_names` to qualified LookML references (`explore.field_name`).

**Alternatives considered**:
- Pre-normalize field names in `NormalizedWorksheet.used_field_names` → would change the normalization contract and could break downstream consumers
- Skip field lists entirely → reduces dashboard utility significantly

**Rationale**: The lookup is cheap (iterate fields once per datasource). Keeps the normalization layer unchanged.

### Decision 5: Fallback for Automatic and unknown mark types

**Choice**: Map to `looker_bar` and emit a LookML comment `# Original Tableau mark: <type> — verify visualization type`.

**Rationale**: `looker_bar` is the most common Looker viz type. The comment makes the fallback explicit and reviewable.

## Data Flow

```
┌──────────────────┐     ┌──────────────────┐     ┌──────────────────┐     ┌──────────────────┐
│    Extractor      │     │   Normalizer     │     │   Renderer       │     │    Writer         │
│                   │     │                  │     │                  │     │                   │
│ WorksheetInv      │     │ NormalizedWS     │     │ DashboardArtifact│     │ dashboards/       │
│  + mark_type  ────┼────▶│  + mark_type ────┼────▶│  dashboard_name  │────▶│  <name>.dashboard │
│                   │     │                  │     │  content          │     │  .lkml            │
│ DashboardInv      │     │ NormalizedDB     │     │                  │     │                   │
│  + worksheets ────┼────▶│  + ws_names  ────┼────▶│                  │     │                   │
└──────────────────┘     └──────────────────┘     └──────────────────┘     └──────────────────┘
```

### Mark Type Mapping Table

```python
_MARK_TYPE_MAP = {
    "bar":       "looker_bar",
    "line":      "looker_line",
    "area":      "looker_area",
    "pie":       "looker_pie",
    "square":    "looker_grid",
    "circle":    "looker_scatter",
    "text":      "looker_single_value",
    "map":       "looker_geo",
    "polygon":   "looker_geo",
    "shape":     "looker_scatter",
    "gantt bar": "looker_bar",
    "ganttbar":  "looker_bar",
}

_FALLBACK_VIZ_TYPE = "looker_bar"
```

### Render Function Signature

```python
class DashboardArtifact(BaseModel):
    dashboard_name: str
    content: str
    warnings: List[str] = []

def render_dashboard(
    dashboard: NormalizedDashboard,
    worksheets: List[NormalizedWorksheet],
    datasources: List[NormalizedDatasource],
    model_name: str = "migrated",
) -> DashboardArtifact:
```

### Writer Integration

`write_lookml_project()` gains a loop after views and model:

```python
if normalized.dashboards:
    dashboards_dir = output_dir / "lookml" / "dashboards"
    dashboards_dir.mkdir(parents=True, exist_ok=True)
    for db in normalized.dashboards:
        artifact = render_dashboard(db, normalized.worksheets, normalized.datasources)
        db_file = dashboards_dir / f"{db.name}.dashboard.lkml"
        db_file.write_text(artifact.content, encoding="utf-8")
```

## Risks / Trade-offs

- **[Incomplete field mapping]** → Worksheet `used_field_names` are raw bracket names like `[Calculation_1216816388371283968]`. Some may not resolve to normalized names (e.g., if the field was excluded during rendering). Mitigation: skip unresolvable fields and emit a comment in the dashboard element.

- **[Automatic mark type ambiguity]** → Tableau's "Automatic" mark is resolved at render time based on pill layout; we can't know the actual chart type. Mitigation: fall back to `looker_bar` with explicit comment.

- **[Datasource-only inputs have no dashboards]** → `.tds` files have no worksheets or dashboards. Mitigation: the writer already checks `if normalized.dashboards`; no dashboard files produced for `.tds` inputs.

## Open Questions

None — the design is straightforward and all decisions are grounded in existing codebase patterns.
