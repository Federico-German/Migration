## MODIFIED Requirements

### Requirement: Translate the supported subset of Tableau calculated fields

**Change**: Add multi-branch `IF/ELSEIF/.../ELSE/END` to the supported translation subset.

#### Scenario: Multi-branch IF/ELSEIF/ELSE translates to CASE WHEN
- **WHEN** a calculated field is `IF [x] >= 0.15 THEN "Strong" ELSEIF [x] >= 0 THEN "Adequate" ELSE "Weak" END`
- **THEN** the system produces `CASE WHEN x >= 0.15 THEN 'Strong' WHEN x >= 0 THEN 'Adequate' ELSE 'Weak' END` with `status="supported"`

#### Scenario: IF/ELSEIF with many branches
- **WHEN** a calculated field has multiple ELSEIF branches (e.g., `IF ... ELSEIF ... ELSEIF ... ELSE ... END`)
- **THEN** the system produces a CASE expression with one `WHEN ... THEN` clause per branch

#### Scenario: IF/ELSEIF with parameter references emits liquid syntax
- **WHEN** a formula is `IF [Sales] >= [Parameter 1] THEN "High" ELSEIF [Sales] >= 0 THEN "Low" ELSE "Negative" END` and `[Parameter 1]` is a known parameter with normalized name `sales_threshold`
- **THEN** the SQL candidate contains `{% parameter sales_threshold %}` in the first WHEN condition

#### Scenario: IF/ELSEIF without ELSE clause
- **WHEN** a calculated field is `IF [x] > 100 THEN "High" ELSEIF [x] > 50 THEN "Medium" END` (no ELSE)
- **THEN** the system produces `CASE WHEN x > 100 THEN 'High' WHEN x > 50 THEN 'Medium' END` (no ELSE clause)

#### Scenario: Simple IF/THEN/ELSE still works (regression)
- **WHEN** a calculated field is `IF [Profit] > 0 THEN "Profitable" ELSE "Not Profitable" END` (no ELSEIF)
- **THEN** the system still produces the `CASE WHEN ... ELSE ... END` translation as before

#### Scenario: Output never contains ELSEIF keyword
- **WHEN** any formula containing `ELSEIF` is translated
- **THEN** the `sql_candidate` never contains the string `ELSEIF`
