## ADDED Requirements

### Requirement: Translate IIF expressions to CASE WHEN

The system SHALL deterministically translate Tableau `IIF(condition, true_value, false_value)` and `IIF(condition, true_value, false_value, null_value)` expressions to SQL CASE WHEN equivalents.

#### Scenario: Simple IIF with two branches
- **WHEN** a calculated field formula is `IIF([Sales] > 0, "Yes", "No")`
- **THEN** the system produces `CASE WHEN sales > 0 THEN 'Yes' ELSE 'No' END` with status `supported`

#### Scenario: IIF with null_value parameter
- **WHEN** a calculated field formula is `IIF([Status] = "Active", 1, 0, -1)`
- **THEN** the system produces `CASE WHEN status IS NULL THEN -1 WHEN status = 'Active' THEN 1 ELSE 0 END` with status `supported`

### Requirement: Translate CASE/WHEN expressions

The system SHALL deterministically translate Tableau `CASE [field] WHEN value THEN result ... END` expressions to SQL CASE equivalents.

#### Scenario: CASE with multiple WHEN branches
- **WHEN** a calculated field formula is `CASE [Region] WHEN "East" THEN 1 WHEN "West" THEN 2 ELSE 0 END`
- **THEN** the system produces `CASE region WHEN 'East' THEN 1 WHEN 'West' THEN 2 ELSE 0 END` with status `supported`

#### Scenario: CASE without ELSE
- **WHEN** a calculated field formula is `CASE [Status] WHEN "Active" THEN 1 WHEN "Inactive" THEN 0 END`
- **THEN** the system produces `CASE status WHEN 'Active' THEN 1 WHEN 'Inactive' THEN 0 END` with status `supported`

### Requirement: Translate DATEADD expressions

The system SHALL deterministically translate Tableau `DATEADD(date_part, increment, date)` to SQL `DATEADD(date_part, increment, field)`.

#### Scenario: DATEADD with field reference
- **WHEN** a calculated field formula is `DATEADD('month', 1, [Order Date])`
- **THEN** the system produces a SQL candidate using `DATEADD('month', 1, order_date)` with status `supported`

### Requirement: Translate DATEDIFF expressions

The system SHALL deterministically translate Tableau `DATEDIFF(date_part, start_date, end_date)` to SQL `DATEDIFF(date_part, start_field, end_field)`.

#### Scenario: DATEDIFF with two field references
- **WHEN** a calculated field formula is `DATEDIFF('day', [Order Date], [Ship Date])`
- **THEN** the system produces a SQL candidate using `DATEDIFF('day', order_date, ship_date)` with status `supported`

### Requirement: Translate CONTAINS expressions

The system SHALL deterministically translate Tableau `CONTAINS(string, substring)` to SQL `LIKE` equivalents.

#### Scenario: CONTAINS with literal substring
- **WHEN** a calculated field formula is `CONTAINS([Customer Name], "Corp")`
- **THEN** the system produces a SQL candidate equivalent to `customer_name LIKE '%Corp%'` with status `supported`

### Requirement: Translate LEFT and RIGHT expressions

The system SHALL deterministically translate Tableau `LEFT(string, n)` and `RIGHT(string, n)` to their SQL equivalents.

#### Scenario: LEFT with integer length
- **WHEN** a calculated field formula is `LEFT([Product Code], 3)`
- **THEN** the system produces `LEFT(product_code, 3)` with status `supported`

#### Scenario: RIGHT with integer length
- **WHEN** a calculated field formula is `RIGHT([SKU], 4)`
- **THEN** the system produces `RIGHT(sku, 4)` with status `supported`

### Requirement: Translate ROUND expressions

The system SHALL deterministically translate Tableau `ROUND(expression, decimals)` to SQL `ROUND(expression, decimals)`.

#### Scenario: ROUND with field and decimal count
- **WHEN** a calculated field formula is `ROUND([Discount], 2)`
- **THEN** the system produces `ROUND(discount, 2)` with status `supported`
