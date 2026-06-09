## ADDED Requirements

### Requirement: Extract bin calculation metadata from XML

The system SHALL detect `<calculation class="bin">` elements and extract their bin-specific attributes: `size` (static bin width), `size-parameter` (Tableau parameter reference for dynamic bins), and `peg` (bin alignment offset). These attributes SHALL be stored on `CalculatedFieldInventory` and carried through normalization.

#### Scenario: Static bin calculation extracted
- **WHEN** a `<column>` has `<calculation class="bin" formula="[MonthlyIncome]" peg="0" size="5297" />`
- **THEN** the resulting `CalculatedFieldInventory` has `calculation_class="bin"`, `bin_size=5297`, `bin_peg=0`, and `bin_size_parameter=None`

#### Scenario: Dynamic bin calculation extracted
- **WHEN** a `<column>` has `<calculation class="bin" formula="[Age]" size-parameter="[Parameters].[Age (bin) Parameter]" />`
- **THEN** the resulting `CalculatedFieldInventory` has `calculation_class="bin"`, `bin_size=None`, `bin_peg=None`, and `bin_size_parameter="[Parameters].[Age (bin) Parameter]"`

#### Scenario: Non-bin calculations are unaffected
- **WHEN** a `<column>` has `<calculation formula="IF [X] > 0 THEN 1 ELSE 0 END" />` with no `class` attribute
- **THEN** `calculation_class` is `None` and all bin-specific attributes are `None`

### Requirement: Carry bin metadata through normalization

The system SHALL propagate bin calculation metadata from `CalculatedFieldInventory` to `NormalizedField` so that downstream stages (baseline, renderer) can distinguish bin fields from regular calculated fields.

#### Scenario: NormalizedField carries bin metadata for static bin
- **WHEN** a `CalculatedFieldInventory` with `calculation_class="bin"` and `bin_size=5297` is normalized
- **THEN** the resulting `NormalizedField` has `calculation_class="bin"`, `bin_size=5297`, and `bin_size_parameter=None`

#### Scenario: NormalizedField carries bin metadata for dynamic bin
- **WHEN** a `CalculatedFieldInventory` with `calculation_class="bin"` and `bin_size_parameter="[Parameters].[Age (bin) Parameter]"` is normalized
- **THEN** the resulting `NormalizedField` has `calculation_class="bin"` and `bin_size_parameter` resolved to the normalized parameter name

### Requirement: Render static bins as LookML tier dimensions

The system SHALL render bin fields with a known static `bin_size` as `type: tier` dimensions in LookML, with tier boundaries computed from the bin size and peg value. The SQL source column SHALL be derived from the field's formula (not the field name), normalized to snake_case.

#### Scenario: Static bin renders as tier
- **WHEN** a field has `calculation_class="bin"`, `bin_size=5297`, `bin_peg=0`, and the source formula references `[MonthlyIncome]`
- **THEN** the LookML output is a `dimension:` block with `type: tier`, `sql: ${TABLE}.monthlyincome ;;`, a `tiers:` list starting at `bin_peg` with increments of `bin_size`, and `style: integer`

#### Scenario: Tier list has reasonable bounds
- **WHEN** a static bin is rendered with `bin_size=5297` and `bin_peg=0`
- **THEN** the `tiers:` list contains at most 20 entries and starts at `bin_peg`

### Requirement: Render dynamic bins with parameter-driven SQL

The system SHALL render bin fields with a `bin_size_parameter` as dimensions whose `sql:` clause uses `{% parameter <name> %}` liquid syntax to compute dynamic bin groups. The SQL source column SHALL be derived from the field's formula, normalized to snake_case.

#### Scenario: Dynamic bin renders with liquid parameter
- **WHEN** a field has `calculation_class="bin"`, `bin_size_parameter` resolving to `age_bin_parameter`, and source formula `[Age]`
- **THEN** the LookML output is a `dimension:` block with `type: number` and `sql:` containing `FLOOR(${TABLE}.age / {% parameter age_bin_parameter %}) * {% parameter age_bin_parameter %}`

### Requirement: Bin field classification

The system SHALL classify bin fields as `dimension` (not `measure`) regardless of their source field's role, since bins are always discrete grouping dimensions.

#### Scenario: Bin field classified as dimension
- **WHEN** a field has `calculation_class="bin"` and `role="dimension"` with `type="ordinal"` or `type="quantitative"`
- **THEN** `classify_field()` returns category `"calculated_dimension"`

### Requirement: Bin extraction is deterministic and LLM-free

The system SHALL produce identical bin extraction and rendering output for identical input and SHALL NOT call OpenAI during bin processing.

#### Scenario: Identical bin input produces identical output
- **WHEN** the same workbook with bin fields is processed twice
- **THEN** the resulting LookML tier/dimension blocks are byte-identical
