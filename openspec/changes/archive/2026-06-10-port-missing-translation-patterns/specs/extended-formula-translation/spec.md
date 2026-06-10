## ADDED Requirements

### Requirement: Translate simple aggregation formulas

The system SHALL deterministically translate standalone simple aggregation formulas (`SUM`, `AVG`, `MIN`, `MAX`, `COUNT`, `COUNTD`) wrapping a single field reference into the equivalent SQL aggregate expression.

#### Scenario: SUM of a single field
- **WHEN** a calculated field is `SUM([Sales])`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `SUM(sales)`

#### Scenario: AVG of a single field
- **WHEN** a calculated field is `AVG([Profit Margin])`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `AVG(profit_margin)`

#### Scenario: COUNTD translates to COUNT DISTINCT
- **WHEN** a calculated field is `COUNTD([Customer ID])`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `COUNT(DISTINCT customer_id)`

#### Scenario: MIN of a single field
- **WHEN** a calculated field is `MIN([Order Date])`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `MIN(order_date)`

#### Scenario: MAX of a single field
- **WHEN** a calculated field is `MAX([Discount])`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `MAX(discount)`

#### Scenario: COUNT of a single field
- **WHEN** a calculated field is `COUNT([Order ID])`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `COUNT(order_id)`

### Requirement: Translate string functions

The system SHALL deterministically translate standalone Tableau string functions (`UPPER`, `LOWER`, `TRIM`, `LEN`, `REPLACE`) into the equivalent SQL expressions.

#### Scenario: UPPER of a field
- **WHEN** a calculated field is `UPPER([Customer Name])`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `UPPER(customer_name)`

#### Scenario: LOWER of a field
- **WHEN** a calculated field is `LOWER([Category])`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `LOWER(category)`

#### Scenario: TRIM of a field
- **WHEN** a calculated field is `TRIM([Product Name])`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `TRIM(product_name)`

#### Scenario: LEN maps to LENGTH
- **WHEN** a calculated field is `LEN([Description])`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `LENGTH(description)`

#### Scenario: REPLACE with string literals
- **WHEN** a calculated field is `REPLACE([Status], "Pending", "In Progress")`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `REPLACE(status, 'Pending', 'In Progress')`

### Requirement: Translate date constants and DATEPART

The system SHALL deterministically translate Tableau date constants (`TODAY()`, `NOW()`) and the `DATEPART` function into standard SQL equivalents.

#### Scenario: TODAY translates to CURRENT_DATE
- **WHEN** a calculated field is `TODAY()`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `CURRENT_DATE()`

#### Scenario: NOW translates to CURRENT_TIMESTAMP
- **WHEN** a calculated field is `NOW()`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `CURRENT_TIMESTAMP()`

#### Scenario: DATEPART translates to EXTRACT
- **WHEN** a calculated field is `DATEPART('year', [Order Date])`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `EXTRACT(YEAR FROM order_date)`

#### Scenario: DATEPART with month part
- **WHEN** a calculated field is `DATEPART('month', [Ship Date])`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `EXTRACT(MONTH FROM ship_date)`

#### Scenario: DATEPART with unknown part falls through
- **WHEN** a calculated field is `DATEPART('iso_week', [Date])`
- **THEN** the system produces `status="needs_human_review"` because `iso_week` is not in the known part mapping

### Requirement: Translate null-handling functions

The system SHALL deterministically translate Tableau null-handling functions (`ZN`, `ISNULL`, `IFNULL`) into the equivalent SQL expressions.

#### Scenario: ZN translates to COALESCE with zero
- **WHEN** a calculated field is `ZN([Discount])`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `COALESCE(discount, 0)`

#### Scenario: ISNULL translates to IS NULL
- **WHEN** a calculated field is `ISNULL([Ship Date])`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `ship_date IS NULL`

#### Scenario: IFNULL with string replacement
- **WHEN** a calculated field is `IFNULL([Preferred Name], "Unknown")`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `COALESCE(preferred_name, 'Unknown')`

#### Scenario: IFNULL with numeric replacement
- **WHEN** a calculated field is `IFNULL([Discount], 0)`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `COALESCE(discount, 0)`

#### Scenario: IFNULL with field replacement
- **WHEN** a calculated field is `IFNULL([Preferred Name], [Legal Name])`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `COALESCE(preferred_name, legal_name)`

### Requirement: Translate wrapped null-safety pattern ZN(AGG)

The system SHALL deterministically translate the composite `ZN(AGG([field]))` pattern — where `AGG` is `SUM`, `AVG`, `MIN`, `MAX`, `COUNT`, or `COUNTD` — into `COALESCE(AGG(field), 0)`. This pattern SHALL be matched before both simple `ZN` and simple aggregation patterns.

#### Scenario: ZN wrapping SUM
- **WHEN** a calculated field is `ZN(SUM([Sales]))`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `COALESCE(SUM(sales), 0)`

#### Scenario: ZN wrapping AVG
- **WHEN** a calculated field is `ZN(AVG([Profit]))`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `COALESCE(AVG(profit), 0)`

#### Scenario: ZN wrapping COUNTD
- **WHEN** a calculated field is `ZN(COUNTD([Customer ID]))`
- **THEN** the system produces `status="supported"` with `sql_candidate` equal to `COALESCE(COUNT(DISTINCT customer_id), 0)`

### Requirement: Existing translation patterns are not regressed

All previously supported patterns (aggregate ratios, IF/THEN/ELSE, IIF, CASE/WHEN, DATEADD, DATEDIFF, CONTAINS, LEFT, RIGHT, ROUND, string concatenation, row-level arithmetic) SHALL continue to produce identical output after the new patterns are added.

#### Scenario: Aggregate ratio still works
- **WHEN** a calculated field is `SUM([Profit]) / SUM([Sales])`
- **THEN** the system still produces `SUM(profit) / NULLIF(SUM(sales), 0)` with `status="supported"`

#### Scenario: IF/THEN/ELSE still works
- **WHEN** a calculated field is `IF [Sales] > 0 THEN "Pos" ELSE "Neg" END`
- **THEN** the system still produces a CASE WHEN expression with `status="supported"`

#### Scenario: String concatenation still works
- **WHEN** a calculated field is `[First Name] + " " + [Last Name]`
- **THEN** the system still produces `CONCAT(first_name, ' ', last_name)` with `status="supported"`
