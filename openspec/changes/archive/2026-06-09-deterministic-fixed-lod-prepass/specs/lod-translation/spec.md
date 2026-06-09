## MODIFIED Requirements

### Requirement: Deterministic path does not emit LOD LookML

The system SHALL NOT emit LookML for LOD fields when running without LLM (`--mode deterministic`) **EXCEPT** for simple FIXED LODs that match the deterministic parser. Simple FIXED LODs that match `parse_simple_fixed_lod()` SHALL produce derived-table views, relationships, and reclassified dimension fields deterministically. Non-matching LOD fields remain `needs_human_review` with a descriptive reason.

#### Scenario: Simple FIXED LOD is handled deterministically
- **GIVEN** a field with formula `{FIXED [Customer ID] : SUM([Sales])}` in deterministic mode
- **WHEN** the baseline builder processes the field
- **THEN** a derived-table view is created, a relationship is added, and the field is reclassified as a dimension with `confidence=1.0` and `needs_human_review=False`

#### Scenario: Complex LOD still skipped by deterministic renderer
- **GIVEN** a field with formula `SUM([Sales]) / {FIXED [Region] : SUM([Sales])}` in deterministic mode
- **WHEN** `render_view()` processes the field
- **THEN** the field is excluded from the output (added to `excluded_fields`)

#### Scenario: INCLUDE LOD still skipped by deterministic renderer
- **GIVEN** a field with `lookml_type="derived_table"` originating from an INCLUDE LOD
- **WHEN** `render_view()` processes the field
- **THEN** the field is excluded from the output (added to `excluded_fields`)

### Requirement: Deterministic translator still rejects LOD

The system SHALL treat simple FIXED LOD formulas as `status="supported"` with a derived-table SQL candidate in `translate_formula()`. All other LOD formulas (INCLUDE, EXCLUDE, embedded, nested) SHALL remain `status="needs_human_review"` with `sql_candidate=None`.

#### Scenario: Simple FIXED LOD produces supported result
- **GIVEN** a formula `{FIXED [Customer ID] : SUM([Sales])}`
- **WHEN** `translate_formula()` is called
- **THEN** the result has `status="supported"` and `sql_candidate` contains `SELECT customer_id, SUM(sales) ...`

#### Scenario: Embedded LOD still rejected
- **GIVEN** a formula `SUM([Sales]) / {FIXED [Region] : SUM([Sales])}`
- **WHEN** `translate_formula()` is called
- **THEN** the result has `status="needs_human_review"` and `sql_candidate=None`

#### Scenario: INCLUDE LOD still rejected
- **GIVEN** a formula `{INCLUDE [Order ID] : SUM([Sales])}`
- **WHEN** `translate_formula()` is called
- **THEN** the result has `status="needs_human_review"` and `sql_candidate=None`
