## MODIFIED Requirements

### Requirement: Translate the supported subset of Tableau calculated fields

The system SHALL detect and translate the following subset of Tableau calculated fields into SQL or LookML candidates: simple arithmetic, simple string concatenation, simple date truncation, simple aggregate ratios (numerator and denominator both `SUM`-like), basic `IF/THEN/ELSE` for non-nested cases, `IIF` ternary expressions, `CASE/WHEN` with multiple branches, `DATEADD`, `DATEDIFF`, `CONTAINS`, `LEFT`/`RIGHT`, and `ROUND`.

#### Scenario: Aggregate ratio with divide-by-zero protection
- **WHEN** a calculated field is `SUM([Profit]) / SUM([Sales])`
- **THEN** the system produces a candidate SQL expression equivalent to `SUM(profit) / NULLIF(SUM(sales), 0)` (or the configured `divide_by_zero_behavior`) and records the source formula

#### Scenario: Simple row-level arithmetic
- **WHEN** a calculated field is a row-level arithmetic expression over existing fields
- **THEN** the system produces a SQL candidate referencing the normalized field identifiers

#### Scenario: Simple IF/THEN/ELSE
- **WHEN** a calculated field is a non-nested `IF [field] THEN value1 ELSE value2 END`
- **THEN** the system produces a `CASE WHEN ... THEN ... ELSE ... END` candidate

#### Scenario: IIF expression
- **WHEN** a calculated field uses `IIF(condition, true_value, false_value)`
- **THEN** the system produces a `CASE WHEN condition THEN true_value ELSE false_value END` candidate

#### Scenario: CASE/WHEN with multiple branches
- **WHEN** a calculated field uses `CASE [field] WHEN v1 THEN r1 WHEN v2 THEN r2 ... END`
- **THEN** the system produces the equivalent SQL CASE expression

#### Scenario: Date function translation
- **WHEN** a calculated field uses `DATEADD` or `DATEDIFF`
- **THEN** the system produces the equivalent SQL date function call

#### Scenario: String function translation
- **WHEN** a calculated field uses `CONTAINS`, `LEFT`, or `RIGHT`
- **THEN** the system produces the equivalent SQL string operation

#### Scenario: ROUND function translation
- **WHEN** a calculated field uses `ROUND(expression, decimals)`
- **THEN** the system produces `ROUND(expression, decimals)` in SQL
