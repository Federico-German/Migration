# Tableau Aggregation Functions

## Overview

Aggregation functions compute a single value from a set of rows. They are "aggregate" calculations in Tableau terminology. All map directly to SQL aggregation functions and have clear LookML equivalents.

---

## SUM

**Syntax:** `SUM(expression)`

**Semantics:** Returns the sum of all values in the expression. Ignores NULL values.

**SQL Equivalent:** `SUM(field)`

**LookML Mapping:**
```lookml
measure: total_sales {
  type: sum
  sql: ${TABLE}.sales ;;
}
```

**Migration Notes:** Direct 1:1 mapping to `type: sum`. If the formula is `SUM([field])` where `[field]` is a plain numeric column, create a `type: sum` measure. If `SUM` is used inside a more complex expression (e.g., ratio), use `type: number` with `sql: ${sum_field} / NULLIF(${other_sum}, 0)`.

---

## AVG

**Syntax:** `AVG(expression)`

**Semantics:** Returns the mean of all values. Ignores NULL values.

**SQL Equivalent:** `AVG(field)`

**LookML Mapping:**
```lookml
measure: avg_order_value {
  type: average
  sql: ${TABLE}.order_value ;;
}
```

**Migration Notes:** Maps to `type: average`. Note that Tableau's AVG and SQL AVG handle NULLs the same way (excluded). Ensure the SQL expression references the underlying column, not an aggregated measure.

---

## COUNT

**Syntax:** `COUNT(expression)` or `COUNT()`

**Semantics:** Counts the number of rows. `COUNT(expression)` counts non-NULL values; Tableau's COUNT without arguments counts all rows.

**SQL Equivalent:** `COUNT(field)` or `COUNT(*)`

**LookML Mapping:**
```lookml
measure: order_count {
  type: count
  drill_fields: [id, order_date, customer_name]
}
```

**Migration Notes:** `COUNT([field])` → `type: count` (counts non-NULL). Plain row count → `type: count` with no `sql` needed (LookML defaults to counting the primary key). For counting a specific field's non-NULL values, use `type: count` with `sql: ${TABLE}.field`.

---

## COUNT_DISTINCT

**Syntax:** `COUNT(DISTINCT expression)` or `COUNTD(expression)`

**Semantics:** Counts the number of unique non-NULL values.

**SQL Equivalent:** `COUNT(DISTINCT field)`

**LookML Mapping:**
```lookml
measure: distinct_customers {
  type: count_distinct
  sql: ${TABLE}.customer_id ;;
}
```

**Migration Notes:** Maps directly to `type: count_distinct`. This is one of the most common calculated fields in Tableau. Always check if the field is a primary key — if so, `type: count` is usually more performant in LookML.

---

## MIN

**Syntax:** `MIN(expression)`

**Semantics:** Returns the minimum value. Works on numbers, strings, and dates.

**SQL Equivalent:** `MIN(field)`

**LookML Mapping:**
```lookml
measure: earliest_order_date {
  type: min
  sql: ${TABLE}.order_date ;;
}
```

**Migration Notes:** Maps to `type: min`. Works for numeric and date fields. For string MIN (first alphabetically), use `type: min` with `sql: ${TABLE}.string_field`.

---

## MAX

**Syntax:** `MAX(expression)`

**Semantics:** Returns the maximum value. Works on numbers, strings, and dates.

**SQL Equivalent:** `MAX(field)`

**LookML Mapping:**
```lookml
measure: latest_order_date {
  type: max
  sql: ${TABLE}.order_date ;;
}
```

**Migration Notes:** Maps to `type: max`. Same considerations as MIN.

---

## MEDIAN

**Syntax:** `MEDIAN(expression)`

**Semantics:** Returns the median (50th percentile) value.

**SQL Equivalent:** Database-dependent (e.g., `PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY field)`)

**LookML Mapping:**
```lookml
measure: median_order_value {
  type: median
  sql: ${TABLE}.order_value ;;
}
```

**Migration Notes:** LookML supports `type: median` but database support varies. Not all databases support median natively. Verify the target database supports `PERCENTILE_CONT`.

---

## STDEV / STDEVP / VAR / VARP

**Syntax:** `STDEV(expression)`, `STDEVP(expression)`, `VAR(expression)`, `VARP(expression)`

**Semantics:** Statistical aggregations (standard deviation, variance). STDEV/VAR use sample formula; STDEVP/VARP use population formula.

**SQL Equivalent:** `STDDEV(field)`, `STDDEV_POP(field)`, `VARIANCE(field)`, `VAR_POP(field)`

**LookML Mapping:** Use `type: number` with raw SQL aggregation:
```lookml
measure: stddev_sales {
  type: number
  sql: STDDEV(${TABLE}.sales) ;;
}
```

**Migration Notes:** LookML does not have native `type: stddev`. Use `type: number` with the SQL aggregate function directly.

---

## Migration Summary Table

| Tableau Function | LookML type | Notes |
|---|---|---|
| SUM | sum | Direct mapping |
| AVG | average | Direct mapping |
| COUNT | count | Direct mapping |
| COUNTD / COUNT(DISTINCT) | count_distinct | Direct mapping |
| MIN | min | Direct mapping |
| MAX | max | Direct mapping |
| MEDIAN | median | DB support required |
| STDEV / STDEVP | number (custom SQL) | No native LookML type |
| VAR / VARP | number (custom SQL) | No native LookML type |
