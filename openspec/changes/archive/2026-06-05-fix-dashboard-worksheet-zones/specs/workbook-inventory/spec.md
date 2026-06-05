## MODIFIED Requirements

### Requirement: Worksheet-to-dashboard usage is recorded

When dashboards reference worksheets, the inventory records, for every dashboard, the list of worksheets it contains.

The zone-matching logic SHALL handle both Tableau zone formats:
1. **Legacy format**: `<zone type="worksheet" name="..." />` — matched by `type == "worksheet"`.
2. **Modern format** (Tableau Desktop 2020+): `<zone name="..." />` with no `type` or `type-v2` attribute — matched by `name` existing in the known worksheet set AND `type-v2` being absent.

Zones with a `type-v2` attribute (e.g. `filter`, `text`, `title`, `color`, `layout-basic`, `layout-flow`) SHALL NOT be treated as worksheet references, even if their `name` matches a known worksheet.

#### Scenario: Dashboard worksheets extracted from modern TWB format
- **WHEN** a dashboard contains `<zone>` elements using the modern `type-v2` convention (no `type="worksheet"` attribute)
- **THEN** zones with a `name` matching a known worksheet and no `type-v2` attribute are recorded as worksheet references

#### Scenario: Filter zones with worksheet names are excluded
- **WHEN** a dashboard contains a `<zone name="SomeSheet" type-v2="filter" ...>` element where `SomeSheet` is a known worksheet
- **THEN** that zone is NOT recorded as a worksheet reference

#### Scenario: Legacy format still works
- **WHEN** a dashboard contains `<zone type="worksheet" name="SomeSheet" />` elements
- **THEN** those zones are still correctly recorded as worksheet references
