## MODIFIED Requirements

### Requirement: Translate the supported subset of Tableau calculated fields

The system SHALL detect and translate the following subset of Tableau calculated fields into SQL or LookML candidates: simple arithmetic, simple string concatenation, simple date truncation, simple aggregate ratios (numerator and denominator both `SUM`-like), basic `IF/THEN/ELSE` for non-nested cases, `IIF` ternary expressions, `CASE/WHEN` with multiple branches, `DATEADD`, `DATEDIFF`, `CONTAINS`, `LEFT`/`RIGHT`, `ROUND`, **simple aggregations (`SUM`, `AVG`, `MIN`, `MAX`, `COUNT`, `COUNTD`)**, **string functions (`UPPER`, `LOWER`, `TRIM`, `LEN`, `REPLACE`)**, **date constants and functions (`TODAY()`, `NOW()`, `DATEPART`)**, **null-handling functions (`ZN`, `ISNULL`, `IFNULL`)**, and **the composite `ZN(AGG([field]))` wrapped null-safety pattern**.

#### Scenario: Aggregate ratio with divide-by-zero protection
- **WHEN** a calculated field is `SUM([Profit]) / SUM([Sales])`
- **THEN** the system produces a candidate SQL expression equivalent to `SUM(profit) / NULLIF(SUM(sales), 0)` (or the configured `divide_by_zero_behavior`) and records the source formula

#### Scenario: Simple row-level arithmetic
- **WHEN** a calculated field is a row-level arithmetic expression over existing fields
- **THEN** the system produces a SQL candidate referencing the normalized field identifiers

#### Scenario: Simple IF/THEN/ELSE
- **WHEN** a calculated field is a non-nested `IF [field] THEN value1 ELSE value2 END`
- **THEN** the system produces a `CASE WHEN ... THEN ... ELSE ... END` candidate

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

#### Scenario: Output never contains ELSEIF keyword
- **WHEN** any formula containing `ELSEIF` is translated
- **THEN** the `sql_candidate` never contains the string `ELSEIF`

#### Scenario: IIF expression
- **WHEN** a calculated field uses `IIF(condition, true_value, false_value)`
- **THEN** the system produces a `CASE WHEN condition THEN true_value ELSE false_value END` candidate

#### Scenario: IIF with null_value parameter
- **WHEN** a calculated field uses `IIF(condition, true_value, false_value, null_value)`
- **THEN** the system produces `CASE WHEN field IS NULL THEN null_value WHEN condition THEN true_value ELSE false_value END`

#### Scenario: CASE/WHEN with multiple branches
- **WHEN** a calculated field uses `CASE [field] WHEN v1 THEN r1 WHEN v2 THEN r2 ... END`
- **THEN** the system produces the equivalent SQL CASE expression

#### Scenario: Date function translation
- **WHEN** a calculated field uses `DATEADD` or `DATEDIFF`
- **THEN** the system produces the equivalent SQL date function call

#### Scenario: String function translation
- **WHEN** a calculated field uses `CONTAINS`, `LEFT`, or `RIGHT`
- **THEN** the system produces the equivalent SQL string operation (`LIKE '%x%'`, `LEFT(col, n)`, `RIGHT(col, n)`)

#### Scenario: ROUND function translation
- **WHEN** a calculated field uses `ROUND(expression, decimals)`
- **THEN** the system produces `ROUND(expression, decimals)` in SQL

#### Scenario: Parameter reference in IF/THEN/ELSE emits liquid syntax
- **WHEN** a formula is `IF [Sales] >= [Parameter 1] THEN "Above" ELSE "Below" END` and `[Parameter 1]` is a known parameter with normalized name `sales_threshold`
- **THEN** the SQL candidate contains `{% parameter sales_threshold %}` in place of a bare column name

#### Scenario: Parameter reference in arithmetic emits liquid syntax
- **WHEN** a formula is `[Sales] * [Parameter 1]` and `[Parameter 1]` is a known parameter with normalized name `discount_rate`
- **THEN** the SQL candidate is `sales * {% parameter discount_rate %}`

#### Scenario: No parameter context leaves behavior unchanged
- **WHEN** `translate_formula()` is called without a `parameters` argument (or with an empty dict)
- **THEN** all `[FieldName]` references are converted to bare column names as before (backward compatible)

#### Scenario: Simple aggregation formula
- **WHEN** a calculated field is `SUM([Sales])`, `AVG([Profit])`, `COUNTD([Customer ID])`, `MIN([Date])`, `MAX([Discount])`, or `COUNT([Rows])`
- **THEN** the system produces the equivalent SQL aggregate (`SUM(sales)`, `AVG(profit)`, `COUNT(DISTINCT customer_id)`, etc.) with `status="supported"`

#### Scenario: String function formula
- **WHEN** a calculated field is `UPPER([Name])`, `LOWER([Name])`, `TRIM([Name])`, `LEN([Name])`, or `REPLACE([Name], "old", "new")`
- **THEN** the system produces `UPPER(name)`, `LOWER(name)`, `TRIM(name)`, `LENGTH(name)`, or `REPLACE(name, 'old', 'new')` with `status="supported"`

#### Scenario: Date constant or DATEPART formula
- **WHEN** a calculated field is `TODAY()`, `NOW()`, or `DATEPART('year', [Date])`
- **THEN** the system produces `CURRENT_DATE()`, `CURRENT_TIMESTAMP()`, or `EXTRACT(YEAR FROM date)` with `status="supported"`

#### Scenario: Null-handling formula
- **WHEN** a calculated field is `ZN([field])`, `ISNULL([field])`, or `IFNULL([field], replacement)`
- **THEN** the system produces `COALESCE(field, 0)`, `field IS NULL`, or `COALESCE(field, replacement)` with `status="supported"`

#### Scenario: Wrapped null-safety formula
- **WHEN** a calculated field is `ZN(SUM([Sales]))` or `ZN(COUNTD([ID]))`
- **THEN** the system produces `COALESCE(SUM(sales), 0)` or `COALESCE(COUNT(DISTINCT id), 0)` with `status="supported"`
