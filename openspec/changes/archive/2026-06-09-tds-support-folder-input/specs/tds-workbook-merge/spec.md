## ADDED Requirements

### Requirement: Merge TDS datasources into workbook inventory by caption

The system SHALL match TDS datasources to workbook datasource stubs using the `caption` field. When a match is found, the TDS datasource SHALL replace the workbook stub, preserving the workbook's internal `name` (used by worksheet references).

#### Scenario: Matching caption replaces workbook stub
- **GIVEN** a workbook with a datasource stub `caption="Sales Data"` (3 fields) and a TDS datasource with `caption="Sales Data"` (50 fields, calculated fields, hierarchies)
- **WHEN** `merge_tds_into_workbook()` is called
- **THEN** the merged workbook's datasource for "Sales Data" has the TDS's 50 fields, calculated fields, and hierarchies, AND the workbook's internal `name` is preserved

#### Scenario: Unmatched workbook datasource kept as-is with warning
- **GIVEN** a workbook with datasource `caption="Orders"` and a TDS with `caption="Sales Data"` (no match)
- **WHEN** `merge_tds_into_workbook()` is called
- **THEN** the "Orders" datasource remains unchanged and a warning is emitted noting the unmatched workbook datasource

#### Scenario: Unmatched TDS datasource produces warning
- **GIVEN** a TDS with `caption="Inventory"` and no workbook datasource with that caption
- **WHEN** `merge_tds_into_workbook()` is called
- **THEN** a warning is emitted noting the TDS datasource has no matching workbook stub

#### Scenario: Workbook internal name preserved after merge
- **GIVEN** a workbook datasource with `name="federated.0k1j2n3"` and `caption="Sales Data"`, and a matching TDS datasource with `name="Sales Data"` and `caption="Sales Data"`
- **WHEN** `merge_tds_into_workbook()` is called
- **THEN** the merged datasource has `name="federated.0k1j2n3"` (from workbook) and the TDS's rich fields

#### Scenario: Worksheets and dashboards preserved from workbook
- **GIVEN** a workbook with worksheets and dashboards, and a matching TDS
- **WHEN** `merge_tds_into_workbook()` is called
- **THEN** the merged `WorkbookInventory` retains all worksheets and dashboards from the workbook

#### Scenario: Datasource with no caption not matched
- **GIVEN** a workbook datasource with `caption=None` and a TDS datasource with `caption="Sales"`
- **WHEN** `merge_tds_into_workbook()` is called
- **THEN** the workbook datasource is not replaced (no caption to match on) and a warning is emitted

### Requirement: Merge is deterministic

The system SHALL produce identical merged output for identical inputs.

#### Scenario: Identical inputs produce identical merge
- **WHEN** the same workbook inventory and TDS datasources are merged twice
- **THEN** the resulting `WorkbookInventory` objects are structurally equal
