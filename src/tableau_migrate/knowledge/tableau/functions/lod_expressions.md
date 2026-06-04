# Tableau Level of Detail (LOD) Expressions

## Overview

LOD expressions allow controlling the granularity of a calculation independently of the view's level of detail. They are one of Tableau's most powerful features and one of the most challenging to migrate.

**Migration Risk: HIGH**

LOD expressions require derived tables or subqueries in SQL to replicate. They are supported in LookML via PDTs (Persistent Derived Tables) or native derived tables, but require careful design.

---

## FIXED LOD

**Syntax:** `{ FIXED [dimension1], [dimension2] : aggregation([measure]) }`

**Semantics:** Computes the aggregation at the specified level of granularity, ignoring any filters or dimensions in the view (except context filters and data source filters).

**Example:**
```
{ FIXED [Customer ID] : SUM([Sales]) }
```
This gives total sales per customer, regardless of any other filters in the view.

**SQL Equivalent:**
```sql
SELECT customer_id, SUM(sales) AS customer_total_sales
FROM orders
GROUP BY customer_id
```
Then joined back to the main query.

**LookML Approach:**
Option 1 — Native Derived Table (recommended for POC):
```lookml
view: customer_sales_summary {
  derived_table: {
    sql: SELECT customer_id, SUM(sales) AS total_sales
         FROM orders
         GROUP BY 1 ;;
  }
  dimension: customer_id { type: string sql: ${TABLE}.customer_id ;; }
  measure: total_sales { type: sum sql: ${TABLE}.total_sales ;; }
}
```
Option 2 — Measure with a fixed dimension context (less flexible).

**Migration Notes:**
- FIXED LOD is the most "migratable" LOD type — the SQL pattern is clear.
- The challenge is that Tableau FIXED LODs are often used as inline calculations inside other formulas.
- In LookML, you typically model this as a separate view joined to the main explore.
- **Risk factors:** FIXED over many dimensions, or FIXED used inside complex formulas.

---

## INCLUDE LOD

**Syntax:** `{ INCLUDE [dimension] : aggregation([measure]) }`

**Semantics:** Computes the aggregation at a finer granularity than the view by including additional dimensions. The result is then re-aggregated to the view level.

**Example:**
```
{ INCLUDE [Order ID] : SUM([Sales]) }
```
In a view showing by customer, this computes SUM of sales per order, then the average of those per customer.

**SQL Equivalent:**
```sql
-- Inner: per Order ID
SELECT customer_id, order_id, SUM(sales) AS order_sales
FROM orders GROUP BY 1,2

-- Outer: average over orders per customer
SELECT customer_id, AVG(order_sales)
FROM (inner query) GROUP BY 1
```

**LookML Approach:**
Create a fanout-aware derived table or use a nested subquery in the measure SQL.

**Migration Risk: HIGH**
INCLUDE LODs are rare and hard to replicate cleanly. Flag these for manual review.

---

## EXCLUDE LOD

**Syntax:** `{ EXCLUDE [dimension] : aggregation([measure]) }`

**Semantics:** Computes the aggregation at a coarser granularity than the view by removing dimensions.

**Example:**
```
{ EXCLUDE [Month] : SUM([Sales]) }
```
In a monthly view, this gives the total sales ignoring the month — typically the grand total.

**SQL Equivalent:**
```sql
SELECT SUM(sales) OVER () AS grand_total  -- window function
-- or
SELECT SUM(sales) FROM orders  -- scalar subquery
```

**LookML Approach:**
Often implemented as a separate measure (e.g., `total_all_time_sales`) with no date filter, or as a window function in a derived table.

**Migration Risk: HIGH**
EXCLUDE LODs depend heavily on what's in the view. The business intent must be understood to pick the right approach.

---

## Nested LOD Expressions

**Example:**
```
{ FIXED [Category] : AVG({ FIXED [Product] : SUM([Sales]) }) }
```

**Migration Risk: VERY HIGH / UNSUPPORTED**
Nested LODs produce nested subqueries that are difficult to replicate without understanding the full data model. Flag as needs_human_review.

---

## LOD Expressions in Filters

LOD expressions used as filters (context filters, dimension filters) are particularly complex because their filter semantics differ from regular calculated fields.

**Migration Risk: HIGH**
Document these carefully and flag for manual review.

---

## Migration Decision Tree for LOD

```
Is it a FIXED LOD?
  → Can the dimensions be identified as a join-able grain?
    → YES: Create derived table view, join to explore → HIGH RISK but doable
    → NO: UNSUPPORTED, needs_human_review

Is it an INCLUDE LOD?
  → UNSUPPORTED, needs_human_review

Is it an EXCLUDE LOD?
  → Is the excluded dimension a time dimension?
    → YES: Create all-time aggregate measure → HIGH RISK but doable
    → NO: UNSUPPORTED, needs_human_review

Is it nested?
  → UNSUPPORTED, needs_human_review
```

---

## Summary

| LOD Type | Migration Risk | Recommended Action |
|---|---|---|
| FIXED | HIGH | Create derived table + join |
| INCLUDE | HIGH | needs_human_review |
| EXCLUDE | HIGH | Case-by-case, likely derived table |
| Nested | VERY HIGH | needs_human_review |
