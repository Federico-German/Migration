# Tableau Date Functions

## Overview

Date functions manipulate and extract information from date/datetime values. They generally map well to SQL date functions. In LookML, dates are best modeled as `dimension_group` with `type: time`, which automatically creates multiple timeframe dimensions.

---

## DATETRUNC

**Syntax:** `DATETRUNC(date_part, date, [start_of_week])`

**Semantics:** Truncates `date` to the specified `date_part` granularity (year, quarter, month, week, day, hour, minute, second).

**SQL Equivalent:**
- Postgres/BigQuery: `DATE_TRUNC('month', date_column)`
- SQL Server: `DATEFROMPARTS(YEAR(date), MONTH(date), 1)` for month
- Snowflake: `DATE_TRUNC('MONTH', date_column)`

**LookML Mapping:**
Best modeled as a dimension_group:
```lookml
dimension_group: order {
  type: time
  timeframes: [raw, date, week, month, quarter, year]
  sql: ${TABLE}.order_date ;;
}
```
This creates `order_date`, `order_week`, `order_month`, etc. automatically.

**Migration Notes:**
DATETRUNC is usually a sign that the field should be a `dimension_group` in LookML, not a calculated dimension. The `timeframes` parameter covers all truncation levels.

---

## DATEDIFF

**Syntax:** `DATEDIFF(date_part, start_date, end_date, [start_of_week])`

**Semantics:** Returns the difference between two dates in the specified date_part units.

**SQL Equivalent:**
- Postgres: `DATE_PART('day', end_date - start_date)`
- BigQuery: `DATE_DIFF(end_date, start_date, DAY)`
- SQL Server: `DATEDIFF(day, start_date, end_date)`
- Snowflake: `DATEDIFF('day', start_date, end_date)`

**LookML Mapping:**
Option 1 — Duration dimension_group:
```lookml
dimension_group: time_to_ship {
  type: duration
  intervals: [hour, day, week]
  sql_start: ${TABLE}.order_date ;;
  sql_end: ${TABLE}.ship_date ;;
}
```

Option 2 — Calculated number dimension:
```lookml
dimension: days_to_ship {
  type: number
  sql: DATEDIFF('day', ${TABLE}.order_date, ${TABLE}.ship_date) ;;
}
```

**Migration Notes:**
`type: duration` in LookML is the idiomatic way to model date differences. It creates `days_to_ship`, `weeks_to_ship`, etc. automatically.

---

## DATEADD

**Syntax:** `DATEADD(date_part, increment, date)`

**Semantics:** Adds `increment` units of `date_part` to `date`.

**SQL Equivalent:**
- Postgres: `date_column + INTERVAL '1 month'`
- BigQuery: `DATE_ADD(date_column, INTERVAL 1 MONTH)`
- SQL Server: `DATEADD(month, 1, date_column)`
- Snowflake: `DATEADD(month, 1, date_column)`

**LookML Mapping:**
```lookml
dimension: next_renewal_date {
  type: date
  sql: DATEADD(year, 1, ${TABLE}.start_date) ;;
}
```

**Migration Notes:**
Use database-specific SQL in the `sql` parameter. Document the target database.

---

## DATEPART

**Syntax:** `DATEPART(date_part, date, [start_of_week])`

**Semantics:** Returns the integer value of the specified `date_part` from the date.

**SQL Equivalent:**
- Postgres: `EXTRACT(MONTH FROM date_column)` or `DATE_PART('month', date_column)`
- BigQuery: `EXTRACT(MONTH FROM date_column)`
- SQL Server: `DATEPART(month, date_column)`

**LookML Mapping:**
```lookml
dimension: order_month_number {
  type: number
  sql: EXTRACT(MONTH FROM ${TABLE}.order_date) ;;
}
```

**Migration Notes:**
Often used to create categorical dimensions (e.g., day of week). In LookML, `dimension_group` timeframes like `day_of_week` cover this automatically.

---

## TODAY / NOW

**Syntax:** `TODAY()`, `NOW()`

**Semantics:** Returns the current date (without time) / current datetime.

**SQL Equivalent:**
- `CURRENT_DATE`, `CURRENT_TIMESTAMP`
- SQL Server: `GETDATE()`

**LookML Mapping:**
```lookml
dimension: days_since_order {
  type: number
  sql: DATEDIFF('day', ${TABLE}.order_date, CURRENT_DATE) ;;
}
```

**Migration Notes:**
`TODAY()` / `NOW()` in calculated fields often indicate "days since" or "is recent" patterns. Model these as number dimensions or yesno dimensions in LookML.

---

## YEAR / MONTH / DAY

**Syntax:** `YEAR(date)`, `MONTH(date)`, `DAY(date)`

**Semantics:** Extracts the year, month, or day from a date as an integer.

**SQL Equivalent:** `YEAR(date)`, `MONTH(date)`, `DAY(date)` or `EXTRACT(YEAR FROM date)`

**LookML Mapping:**
```lookml
dimension: order_year {
  type: number
  sql: YEAR(${TABLE}.order_date) ;;
}
```

**Migration Notes:**
If the intent is grouping/filtering by year/month/day, use `dimension_group` with appropriate `timeframes` instead of separate calculated dimensions. It's cleaner and more maintainable.

---

## MAKETIME / MAKEDATE / MAKEDATETIME

**Syntax:** `MAKEDATE(year, month, day)`, `MAKETIME(hours, minutes, seconds)`, `MAKEDATETIME(date, time)`

**Semantics:** Constructs a date/time value from components.

**SQL Equivalent:** `DATE(year, month, day)` (BigQuery), `DATEFROMPARTS(y, m, d)` (SQL Server), `MAKE_DATE(y, m, d)` (Postgres)

**LookML Mapping:**
```lookml
dimension: fiscal_year_start {
  type: date
  sql: DATE(${TABLE}.fiscal_year, 1, 1) ;;
}
```

---

## Migration Summary

| Tableau Function | LookML Approach | Type |
|---|---|---|
| DATETRUNC | dimension_group timeframes | time |
| DATEDIFF | dimension_group (duration) or number dimension | duration / number |
| DATEADD | Custom SQL in dimension | date |
| DATEPART | number dimension or dimension_group timeframe | number |
| TODAY / NOW | CURRENT_DATE / CURRENT_TIMESTAMP in SQL | varies |
| YEAR / MONTH / DAY | dimension_group timeframes (preferred) | time |
| MAKEDATE / MAKETIME | Custom SQL | date |

**Key insight:** Most Tableau date calculations can be replaced by LookML `dimension_group` with `type: time`. The `timeframes` parameter automatically generates year, quarter, month, week, date, and more variants.
