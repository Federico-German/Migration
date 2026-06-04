# Tableau Data Types

## Overview

Tableau has 6 primary data types. Understanding the mapping to LookML types is essential for correct field classification during migration.

---

## Tableau Type System

| Tableau Type | Description | Examples |
|---|---|---|
| STRING | Text values | "Hello", "2024-01-01" (as string), "NY" |
| INTEGER | Whole numbers | 1, 42, -100 |
| REAL | Floating-point numbers | 3.14, -0.5, 1234.56 |
| DATE | Date without time | 2024-01-15 |
| DATETIME | Date with time | 2024-01-15 14:30:00 |
| BOOLEAN | True/False values | TRUE, FALSE |

---

## STRING

**Tableau behavior:** Text of arbitrary length. Tableau cannot aggregate strings (no SUM of strings). Used for dimensions only.

**LookML Mapping:**
- As a **dimension**: `type: string`
- As a **categorical field**: `type: string`

**Common patterns:**
- Product names, customer names, status codes, geographic names.
- String fields used in CASE WHEN → still `type: string`.

```lookml
dimension: customer_name {
  type: string
  sql: ${TABLE}.customer_name ;;
}
```

---

## INTEGER

**Tableau behavior:** Whole numbers. Can be used as dimensions (IDs, counts) or measures (quantities).

**LookML Mapping:**
- As a **dimension** (ID, category code): `type: number`
- As a **primary key**: `type: number` with `primary_key: yes`
- As a **measure**: `type: count`, `type: sum`, or `type: number`

```lookml
dimension: order_id {
  type: number
  primary_key: yes
  sql: ${TABLE}.order_id ;;
}
```

**Migration Notes:**
Integer fields used as IDs should have `primary_key: yes` on the most granular view. Integer fields representing quantities that will be aggregated should be modeled as measures.

---

## REAL

**Tableau behavior:** Decimal numbers. Tableau's primary numeric type for currency, rates, ratios.

**LookML Mapping:**
- As a **dimension**: `type: number`
- As a **measure**: `type: sum`, `type: average`, `type: number`

```lookml
measure: total_revenue {
  type: sum
  sql: ${TABLE}.revenue ;;
  value_format_name: usd
}
```

**Migration Notes:**
Financial fields (prices, amounts) → `type: sum` measure with `value_format_name: usd`. Ratio fields → `type: number` measure. Percentage fields → `type: number` with `value_format_name: percent_2`.

---

## DATE

**Tableau behavior:** Date without time component. Supports all date functions (DATETRUNC, DATEPART, etc.).

**LookML Mapping:**
- **Always use `dimension_group` with `type: time`**:
```lookml
dimension_group: order {
  type: time
  timeframes: [raw, date, week, month, quarter, year]
  datatype: date
  sql: ${TABLE}.order_date ;;
}
```

**Migration Notes:**
Single date dimensions in Tableau should become `dimension_group` in LookML. The `datatype: date` tells LookML the field is a DATE (no time). Timeframes generate `order_date`, `order_week`, `order_month`, etc.

---

## DATETIME

**Tableau behavior:** Date with time component. Supports truncation to any time granularity.

**LookML Mapping:**
- **Use `dimension_group` with `type: time`** (default datatype is timestamp):
```lookml
dimension_group: created {
  type: time
  timeframes: [raw, time, date, week, month, quarter, year]
  sql: ${TABLE}.created_at ;;
}
```

**Migration Notes:**
`datatype` defaults to `timestamp` in LookML, which is appropriate for DATETIME fields. The `raw` timeframe gives the original value. `time` gives a datetime string.

---

## BOOLEAN

**Tableau behavior:** TRUE/FALSE values. Often created by comparison expressions or ISNULL checks.

**LookML Mapping:**
- `type: yesno`

```lookml
dimension: is_returned {
  type: yesno
  sql: ${TABLE}.is_returned ;;
}
```

**Migration Notes:**
Any field or calculated field that produces a boolean → `type: yesno` in LookML. Tableau boolean calculations using IIF, ISNULL, CONTAINS, etc. → `type: yesno` with equivalent SQL.

---

## Type Inference Heuristics for Migration

When migrating a Tableau field without explicit type information:

1. **Name contains "id", "key", "code"** → INTEGER/STRING dimension, consider `primary_key`.
2. **Name contains "date", "time", "at", "on"** → DATE/DATETIME → `dimension_group`.
3. **Name starts with "is_", "has_", "can_"** → BOOLEAN → `type: yesno`.
4. **Name contains "amount", "revenue", "sales", "price", "cost"** → REAL → `type: sum` measure.
5. **Name contains "count", "num_", "number_of"** → INTEGER → `type: count` or `type: sum` measure.
6. **Name contains "rate", "ratio", "pct", "percent"** → REAL → `type: number` measure (ratio).
7. **Everything else that is text** → STRING → `type: string` dimension.

---

## LookML Type Quick Reference

| LookML Type | Use Case | Notes |
|---|---|---|
| string | Text fields, categories | Most common dimension type |
| number | Numeric dimensions, IDs, ratios | Also used for calculated measures |
| yesno | Boolean flags | True/False, yes/no |
| date | Date dimensions (rarely used alone) | Prefer dimension_group |
| time | Not a field type; timeframes in dimension_group | |
| tier | Binned numeric ranges | Equivalent to Tableau bins |
| zipcode | Zip/postal codes | Enables map visualization |
| sum | Additive numeric measures | Most common measure type |
| count | Row counts | No sql needed for PK count |
| count_distinct | Unique value counts | Requires sql parameter |
| average | Mean of numeric values | |
| min / max | Min/max values | |
| median | Median values | DB support required |
