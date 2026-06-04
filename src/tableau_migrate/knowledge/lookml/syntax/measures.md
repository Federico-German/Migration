# LookML Measures

## Overview

A `measure` in LookML is an aggregate field — it performs a calculation across rows (SUM, COUNT, AVG, etc.). Measures map to Tableau's aggregate calculated fields and metrics.

---

## Basic Syntax

```lookml
measure: total_revenue {
  type: sum
  sql: ${TABLE}.revenue ;;
  label: "Total Revenue"
  description: "Sum of all revenue."
  value_format_name: usd
}
```

---

## Required Parameters

| Parameter | Description |
|---|---|
| `type` | Aggregation type (see types below) |
| `sql` | SQL expression for the field (not required for `type: count`) |

---

## Common Optional Parameters

| Parameter | Description |
|---|---|
| `label` | Human-readable name in UI |
| `description` | Tooltip text |
| `hidden` | Hide from UI |
| `value_format` | Display format string |
| `value_format_name` | Named format (usd, percent_2, etc.) |
| `drill_fields` | Fields shown when user clicks for detail |
| `filters` | Filter conditions applied to the measure |
| `tags` | Categorization tags |
| `group_label` | UI grouping sub-header |
| `html` | Custom HTML rendering |
| `link` | URL action |
| `direction` | For `type: percent_of_total`: row or column |
| `approximate` | For `type: count_distinct`: use HyperLogLog approximation |
| `approximate_threshold` | Threshold above which to use approximation |

---

## Measure Types

### `type: count`
Counts the number of rows. Uses the view's primary key by default. No `sql` parameter needed.
```lookml
measure: order_count {
  type: count
  drill_fields: [id, customer_name, order_date]
}
```

To count a specific non-null column:
```lookml
measure: customers_with_email {
  type: count
  sql: ${TABLE}.email ;;
}
```

### `type: count_distinct`
Counts unique non-null values. Requires `sql` parameter.
```lookml
measure: unique_customers {
  type: count_distinct
  sql: ${TABLE}.customer_id ;;
}
```

### `type: sum`
Sum of values. Requires `sql` parameter pointing to a numeric column.
```lookml
measure: total_sales {
  type: sum
  sql: ${TABLE}.sales_amount ;;
  value_format_name: usd
}
```

### `type: average`
Average (mean) of values. Requires `sql` parameter.
```lookml
measure: avg_order_value {
  type: average
  sql: ${TABLE}.order_value ;;
  value_format_name: usd
}
```

### `type: min`
Minimum value. Requires `sql` parameter.
```lookml
measure: earliest_order {
  type: min
  sql: ${TABLE}.order_date ;;
}
```

### `type: max`
Maximum value. Requires `sql` parameter.
```lookml
measure: latest_order {
  type: max
  sql: ${TABLE}.order_date ;;
}
```

### `type: number`
A calculated measure that references other measures. Used for ratios, percent differences, and complex formulas. **Does not aggregate rows** — it computes from already-aggregated measure values.
```lookml
measure: profit_margin {
  type: number
  sql: ${total_profit} / NULLIF(${total_revenue}, 0) ;;
  value_format_name: percent_2
}
```

**Key rule:** In `type: number` measures, reference other measures with `${measure_name}`, not `${TABLE}.column`. The SQL runs after aggregation.

### `type: median`
Median value. Database support required (not all databases support PERCENTILE_CONT).
```lookml
measure: median_order_value {
  type: median
  sql: ${TABLE}.order_value ;;
}
```

### `type: percentile`
A specific percentile. Requires `percentile` parameter.
```lookml
measure: p90_latency {
  type: percentile
  percentile: 90
  sql: ${TABLE}.response_time_ms ;;
}
```

### `type: list`
Concatenates values into a list (database-dependent).
```lookml
measure: product_list {
  type: list
  list_field: product_name
}
```

### `type: percent_of_total`
Row's value as a percentage of the total (uses Looker post-query calculation).
```lookml
measure: pct_of_total_revenue {
  type: percent_of_total
  sql: ${total_revenue} ;;
  direction: "column"
}
```

### `type: running_total`
Cumulative sum across rows (Looker post-query, not SQL window function).
```lookml
measure: running_revenue {
  type: running_total
  sql: ${total_revenue} ;;
}
```

---

## Filtered Measures

Apply conditions to scope an aggregate measure:
```lookml
measure: returning_customer_orders {
  type: count
  filters: [customers.is_returning: "yes"]
}
```

Or using SQL filter:
```lookml
measure: completed_orders {
  type: count
  filters: [status: "complete"]
}
```

---

## Drill Fields

Specify which fields appear when a user clicks a measure value:
```lookml
measure: order_count {
  type: count
  drill_fields: [id, customer_name, order_date_date, total_amount]
}
```

---

## Aggregate Ratio Pattern (Common Migration Target)

Tableau ratio formula: `SUM([Revenue]) / SUM([Cost])`

LookML equivalent:
```lookml
measure: total_revenue {
  type: sum
  sql: ${TABLE}.revenue ;;
  hidden: yes
}
measure: total_cost {
  type: sum
  sql: ${TABLE}.cost ;;
  hidden: yes
}
measure: revenue_to_cost_ratio {
  type: number
  sql: ${total_revenue} / NULLIF(${total_cost}, 0) ;;
  value_format_name: decimal_2
}
```

**Key:** Always use `NULLIF(denominator, 0)` to prevent division-by-zero errors.

---

## Migration from Tableau Notes

- Tableau `SUM([field])` → `type: sum`
- Tableau `COUNT([field])` or `COUNT()` → `type: count`
- Tableau `COUNTD([field])` → `type: count_distinct`
- Tableau `AVG([field])` → `type: average`
- Tableau `MIN([field])` → `type: min`
- Tableau `MAX([field])` → `type: max`
- Tableau ratio `SUM(x)/SUM(y)` → `type: number` referencing two sum measures
- Tableau STDEV/VAR → `type: number` with custom SQL aggregate
