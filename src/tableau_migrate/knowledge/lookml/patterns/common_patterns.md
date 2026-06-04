# LookML Common Patterns

## Overview

This document covers recurring LookML patterns that arise frequently when migrating Tableau workbooks. Each pattern includes the Tableau analog and the recommended LookML implementation.

---

## 1. Aggregate Ratio Measure

**Tableau equivalent:** `SUM([Profit]) / SUM([Sales])`

**Pattern:** Two sum measures (hidden) plus a derived number measure.

```lookml
measure: total_profit {
  type: sum
  sql: ${TABLE}.profit ;;
  hidden: yes
}

measure: total_sales {
  type: sum
  sql: ${TABLE}.sales ;;
  hidden: yes
}

measure: profit_margin {
  type: number
  sql: ${total_profit} / NULLIF(${total_sales}, 0) ;;
  value_format_name: percent_2
  description: "Profit as a percentage of total sales."
}
```

**Key rules:**
- Always use `NULLIF(denominator, 0)` to prevent division-by-zero.
- Reference measures with `${measure_name}`, not `${TABLE}.column`.
- The component measures can be `hidden: yes` if only the ratio is useful.

---

## 2. Yes/No Flag Dimension

**Tableau equivalent:** `IF [return_date] IS NOT NULL THEN TRUE ELSE FALSE END` or `ISNULL([ship_date])`

```lookml
dimension: is_returned {
  type: yesno
  sql: ${TABLE}.return_date IS NOT NULL ;;
  description: "Whether this order has been returned."
}

dimension: is_high_value {
  type: yesno
  sql: ${TABLE}.order_amount >= 1000 ;;
}

dimension: has_discount {
  type: yesno
  sql: ${TABLE}.discount > 0 ;;
}
```

**Usage:** `type: yesno` dimensions automatically create "Yes/No" filter options and display as checkboxes.

---

## 3. CASE-Based Dimension (Segmentation)

**Tableau equivalent:** `IF [Sales] >= 10000 THEN "Enterprise" ELSEIF [Sales] >= 1000 THEN "Mid" ELSE "SMB" END`

```lookml
dimension: customer_segment {
  type: string
  sql: CASE
    WHEN ${TABLE}.annual_revenue >= 1000000 THEN 'Enterprise'
    WHEN ${TABLE}.annual_revenue >= 100000  THEN 'Mid-Market'
    WHEN ${TABLE}.annual_revenue >= 10000   THEN 'SMB'
    ELSE 'Micro'
  END ;;
  description: "Customer segment based on annual revenue."
}
```

Or using the LookML `case` shorthand:
```lookml
dimension: customer_segment {
  type: string
  case: {
    when: { sql: ${TABLE}.annual_revenue >= 1000000 ;; label: "Enterprise" }
    when: { sql: ${TABLE}.annual_revenue >= 100000  ;; label: "Mid-Market" }
    when: { sql: ${TABLE}.annual_revenue >= 10000   ;; label: "SMB" }
    else: "Micro"
  }
}
```

---

## 4. Date Handling (Dimension Group)

**Tableau equivalent:** Date dimension on the view, DATETRUNC in calculated fields.

```lookml
dimension_group: order {
  type: time
  timeframes: [raw, date, week, month, quarter, year, day_of_week, month_name]
  datatype: date
  sql: ${TABLE}.order_date ;;
  description: "Date when the order was placed."
}
```

**Common additions for time series analysis:**
```lookml
dimension_group: created {
  type: time
  timeframes: [raw, time, date, hour, week, month, quarter, year]
  sql: ${TABLE}.created_at ;;
}
```

---

## 5. Percent of Total

**Tableau equivalent:** Using a FIXED LOD or table calculation for percent of total.

Option 1 — `type: percent_of_total` (Looker post-query):
```lookml
measure: pct_of_revenue {
  type: percent_of_total
  sql: ${total_revenue} ;;
  direction: "column"
}
```

Option 2 — Window function in derived table (more precise, for migration):
```lookml
view: revenue_with_pct {
  derived_table: {
    sql: SELECT
           category,
           SUM(revenue) AS category_revenue,
           SUM(revenue) / SUM(SUM(revenue)) OVER () AS pct_of_total
         FROM orders
         GROUP BY 1 ;;
  }
}
```

---

## 6. Filtered Measure (Conditional Aggregation)

**Tableau equivalent:** `SUM(IF [status] = "complete" THEN [revenue] ELSE 0 END)` or using a set.

```lookml
measure: completed_revenue {
  type: sum
  sql: CASE WHEN ${TABLE}.status = 'complete' THEN ${TABLE}.revenue ELSE 0 END ;;
  description: "Revenue from completed orders only."
}
```

Or using `filters`:
```lookml
measure: completed_order_count {
  type: count
  filters: [status: "complete"]
  description: "Count of completed orders."
}
```

---

## 7. NULL Handling (ZN / IFNULL Pattern)

**Tableau equivalent:** `ZN([field])` or `IFNULL([field], 0)`

```lookml
dimension: quantity {
  type: number
  sql: COALESCE(${TABLE}.quantity, 0) ;;
}

measure: total_quantity {
  type: sum
  sql: COALESCE(${TABLE}.quantity, 0) ;;
}
```

---

## 8. Running Total / Cumulative Sum

**Tableau equivalent:** `RUNNING_SUM(SUM([Sales]))` table calculation.

Note: Table calculations cannot be directly migrated. Options:

Option 1 — `type: running_total` (Looker post-query, order-dependent):
```lookml
measure: running_revenue {
  type: running_total
  sql: ${total_revenue} ;;
}
```

Option 2 — Window function in derived table (when ordering is fixed):
```lookml
derived_table: {
  sql: SELECT
         order_date,
         SUM(revenue) AS daily_revenue,
         SUM(SUM(revenue)) OVER (ORDER BY order_date) AS cumulative_revenue
       FROM orders
       GROUP BY 1 ;;
}
```

---

## 9. Tier / Bin Dimension

**Tableau equivalent:** Creating a bin on a measure field.

```lookml
dimension: order_size_tier {
  type: tier
  tiers: [0, 50, 200, 500, 1000, 5000]
  sql: ${TABLE}.order_amount ;;
  style: integer
  description: "Order size bucket."
}
```

---

## 10. Composite String Dimension

**Tableau equivalent:** `[First Name] + " " + [Last Name]`

```lookml
dimension: full_name {
  type: string
  sql: CONCAT(${TABLE}.first_name, ' ', ${TABLE}.last_name) ;;
  description: "Customer's full name."
}
```

---

## 11. Count with Distinct

**Tableau equivalent:** `COUNTD([customer_id])`

```lookml
measure: unique_customers {
  type: count_distinct
  sql: ${TABLE}.customer_id ;;
  description: "Number of unique customers."
}
```

---

## 12. Parameterized Dimension (Dynamic Threshold)

**Tableau equivalent:** Parameter + IF/THEN using parameter value.

```lookml
parameter: revenue_threshold {
  type: number
  default_value: "1000"
  label: "Revenue Threshold"
}

dimension: meets_threshold {
  type: yesno
  sql: ${TABLE}.revenue >= {% parameter revenue_threshold %} ;;
  description: "Whether revenue meets the threshold parameter."
}
```
