# Tableau-Specific Behavior

## Overview

This document covers Tableau concepts that have no direct equivalent in LookML or SQL, and that significantly affect how calculations behave. Understanding these is essential for correct migration decisions.

---

## Addressing and Partitioning

**What it is:** In table calculations, "addressing" defines which marks to compute across (the direction), and "partitioning" defines which marks to restart the computation for (the scope). These are view-level properties, not data-level.

**Example:** In a bar chart of Sales by Month by Region:
- Partitioning by Region, addressing by Month: RUNNING_SUM restarts for each region, running across months.
- Partitioning by Month, addressing by Region: RUNNING_SUM restarts for each month, running across regions.

**Migration impact:** UNSUPPORTED. Addressing and partitioning are purely visual concepts. Any calculation that uses or depends on them cannot be migrated to LookML.

**Identification:** Calculations using WINDOW_*, RUNNING_*, RANK, INDEX, FIRST, LAST, LOOKUP, SIZE, or any table calculation function implicitly depend on addressing/partitioning.

---

## Compute Using / Specific Dimensions

**What it is:** A table calculation's "Compute Using" setting tells Tableau which dimensions to use for addressing. Options: "Table (Across)", "Table (Down)", "Table (Across then Down)", specific dimensions.

**Migration impact:** UNSUPPORTED. This setting determines the result of table calculations and cannot be replicated outside Tableau's viz engine.

---

## Marks Card Context

**What it is:** Tableau calculations run in the context of the marks card. The same formula can produce different results when different dimensions are on the view.

**Example:** `SUM([Sales])` always gives the total at the current level of detail in the view. When Month is on the view, it's monthly totals. When both Month and Region are on the view, it's totals per month-region combination.

**Migration impact:** LookML aggregations are defined at the explore level, not the view level. This is a fundamental difference. LookML's `type: sum` always sums the underlying column; the granularity is controlled by the SQL query (GROUP BY), not by a viz setting.

**Implication for migration:** LookML is generally more explicit. A "sum per customer" measure must be defined explicitly in LookML, whereas in Tableau you'd just have `SUM([Sales])` and the granularity is determined by what's in the view.

---

## Aggregation vs. Row-Level Calculations

**What it is:** Tableau distinguishes between:
- **Aggregate calculations**: Operate on aggregated data (e.g., `SUM([Sales]) / SUM([Quantity])`). Run at query time.
- **Row-level calculations**: Operate on individual rows (e.g., `[Price] * [Quantity]`). Can be used as dimensions or inside aggregations.

**Migration impact:**
- Row-level calculations → `dimension` in LookML with the formula as SQL.
- Aggregate calculations using aggregate functions → `measure` in LookML.
- Aggregate calculations that *combine* aggregations (e.g., ratio metrics) → `type: number` measure with `sql: ${sum_measure} / NULLIF(${count_measure}, 0)`.

**Common pitfall:** Tableau allows mixing aggregate and non-aggregate in some contexts (disaggregation). LookML requires measures to be pure aggregations.

---

## Data Blending

**What it is:** Tableau's data blending allows combining data from two different data sources in a single view, using a link field. The secondary data source is aggregated first, then joined to the primary.

**SQL Equivalent:** LEFT JOIN with pre-aggregated subquery.

**Migration impact:** HIGH RISK. Data blending in Tableau often indicates complex data relationships. In LookML:
- Model each data source as a separate view.
- Create an explore with appropriate joins.
- Ensure the join is at the correct granularity.

**Identification:** Multi-source workbooks with blend relationships.

---

## Parameters

**What it is:** Tableau parameters are user-controlled variables that can be referenced in calculations, filters, and reference lines.

**Examples:**
- `[Profit Ratio Parameter]` — a number parameter used to threshold profit ratios.
- `[Date Granularity]` — a string parameter to switch between Day/Week/Month views.

**LookML equivalent:**
- Simple value parameters → Looker parameters (dashboard filters, explore filters).
- Dynamic calculation switching → LookML `parameter` field with liquid templating.

**Migration impact:** MEDIUM RISK. Simple parameters (threshold values) are easy to migrate. Dynamic calculation switching (using parameter to change measures) requires Looker's `parameter` + liquid variable approach, which is more complex.

**Example migration:**
Tableau: `IF [Sales] >= [Target Parameter] THEN "Met" ELSE "Missed" END`
LookML:
```lookml
parameter: sales_target {
  type: number
  default_value: "1000"
}
dimension: target_status {
  type: string
  sql: CASE WHEN ${TABLE}.sales >= {% parameter sales_target %} THEN 'Met' ELSE 'Missed' END ;;
}
```

---

## Sets

**What it is:** Tableau sets are custom subsets of members in a dimension. They can be based on conditions, top N, or manual selection.

**LookML equivalent:**
- Condition-based sets → `type: yesno` dimension or filter.
- Top N sets → complex; requires ranking in a derived table.

**Migration impact:** MEDIUM RISK for condition-based, HIGH RISK for dynamic sets.

---

## Bins

**What it is:** Tableau bins create a new dimension that groups a continuous measure into ranges of equal size.

**SQL Equivalent:** `FLOOR(field / bin_size) * bin_size` or `CASE WHEN field < n THEN '0-n'...`

**LookML equivalent:**
```lookml
dimension: order_amount_tier {
  type: tier
  tiers: [0, 100, 500, 1000, 5000]
  sql: ${TABLE}.order_amount ;;
  style: integer
}
```

**Migration Notes:** LookML's `type: tier` is the direct equivalent of Tableau bins.

---

## Null Handling Differences

**Tableau defaults:**
- Tableau shows NULL values as blanks in string fields.
- Tableau excludes NULLs from most aggregations (SUM, AVG, COUNT).
- `ZN([field])` is a common pattern to treat NULL as 0.

**LookML/SQL behavior:**
- SQL `SUM` and `AVG` also exclude NULLs (consistent).
- `COALESCE(field, 0)` is the SQL equivalent of `ZN`.
- String NULL vs. empty string: check for both in migration.

**Migration Notes:** ZN() → `COALESCE(field, 0)`. ISNULL() → `IS NULL`. NULL string handling → `COALESCE(field, '')` or explicit IS NULL checks.
