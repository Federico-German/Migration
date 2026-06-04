# Tableau Type Conversion Functions

## Overview

Type conversion functions explicitly cast values between Tableau's data types. They map to SQL CAST or CONVERT expressions.

---

## INT

**Syntax:** `INT(expression)`

**Semantics:** Converts `expression` to an integer by truncating (not rounding) decimal values. For strings, parses the integer portion. For booleans, TRUE→1, FALSE→0.

**SQL Equivalent:** `CAST(expression AS INTEGER)` or `TRUNC(expression)::INT` (Postgres)

**LookML Mapping:**
```lookml
dimension: quantity_int {
  type: number
  sql: CAST(${TABLE}.quantity_raw AS INTEGER) ;;
}
```

**Migration Notes:**
INT truncates (towards zero), not rounds. If the Tableau formula uses INT for rounding, check if ROUND should be used instead.

---

## FLOAT

**Syntax:** `FLOAT(expression)`

**Semantics:** Converts `expression` to a floating-point number.

**SQL Equivalent:** `CAST(expression AS FLOAT)` or `CAST(expression AS DECIMAL)` or `::FLOAT` (Postgres)

**LookML Mapping:**
```lookml
dimension: price_float {
  type: number
  sql: CAST(${TABLE}.price_text AS FLOAT) ;;
}
```

**Migration Notes:**
Use `CAST AS FLOAT` or `CAST AS DOUBLE` depending on the target database. For financial precision, `DECIMAL` may be more appropriate than `FLOAT`.

---

## STR

**Syntax:** `STR(expression)`

**Semantics:** Converts `expression` to a string.

**SQL Equivalent:** `CAST(expression AS VARCHAR)` or `expression::TEXT` (Postgres) or `TO_CHAR(expression)` (Oracle)

**LookML Mapping:**
```lookml
dimension: order_id_string {
  type: string
  sql: CAST(${TABLE}.order_id AS VARCHAR) ;;
}
```

**Migration Notes:**
String conversion is common for creating composite keys or display values. Verify the format of the output (e.g., `TO_CHAR` for Oracle may need format strings).

---

## DATE

**Syntax:** `DATE(expression)`

**Semantics:** Converts `expression` to a date (without time). Works on strings (parses date) and datetimes (truncates time).

**SQL Equivalent:**
- `CAST(expression AS DATE)`
- `DATE(expression)` (MySQL, BigQuery)
- `expression::DATE` (Postgres)
- `CONVERT(DATE, expression)` (SQL Server)

**LookML Mapping:**
```lookml
dimension: order_date_only {
  type: date
  sql: CAST(${TABLE}.order_datetime AS DATE) ;;
}
```

**Migration Notes:**
Often seen when a DATETIME field needs to be treated as a date. In LookML, `dimension_group` with `type: time` and `timeframes: [date]` is the idiomatic approach.

---

## DATETIME

**Syntax:** `DATETIME(expression)`

**Semantics:** Converts `expression` to a datetime (with time). Works on dates (adds midnight time) and strings.

**SQL Equivalent:**
- `CAST(expression AS TIMESTAMP)` or `CAST(expression AS DATETIME)`
- `expression::TIMESTAMP` (Postgres)

**LookML Mapping:**
```lookml
dimension_group: order {
  type: time
  timeframes: [raw, date, week, month]
  sql: CAST(${TABLE}.order_date_str AS TIMESTAMP) ;;
}
```

**Migration Notes:**
DATETIME conversion is common when a string field contains date/time data. Use `dimension_group` with `type: time`.

---

## BOOL

**Syntax:** `BOOL(expression)`

**Semantics:** Converts expression to boolean. Numeric 0 → FALSE, non-zero → TRUE. String "true"/"True"/"TRUE" → TRUE.

**SQL Equivalent:** `CAST(expression AS BOOLEAN)` or explicit comparisons: `expression != 0`

**LookML Mapping:**
```lookml
dimension: is_active {
  type: yesno
  sql: ${TABLE}.active_flag != 0 ;;
}
```

**Migration Notes:**
Boolean conversions usually indicate a `type: yesno` field in LookML. Use an explicit comparison rather than CAST for maximum compatibility.

---

## Migration Summary Table

| Tableau Function | SQL Equivalent | LookML Type |
|---|---|---|
| INT | CAST AS INTEGER | number |
| FLOAT | CAST AS FLOAT | number |
| STR | CAST AS VARCHAR | string |
| DATE | CAST AS DATE | date (or dimension_group) |
| DATETIME | CAST AS TIMESTAMP | dimension_group type: time |
| BOOL | CAST AS BOOLEAN / comparison | yesno |
